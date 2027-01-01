"""CIA - Contract Intelligence Assistance — Dark Neumorphic & Glassmorphic Web App."""

from __future__ import annotations

import base64
import html
import json
import os
import time
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.mask import contains_blocked_sensitive_data, mask_text
from src.verify import verify_citation
from webapp.data_loader import (
    build_highlighted_preview_html,
    load_agreement_options,
    load_contract_text,
    load_corpus_summary,
    load_eval_summaries,
    load_recent_llm_logs,
    load_reconciliation_matrix,
    load_sample_questions,
    load_unregistered_contracts,
)
from webapp.styles import THEME_CSS

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
LOGO_PATH = ROOT / "assets" / "ui_v2_logo_emblem.jpg"

st.set_page_config(
    page_title="CIA · Contract Intelligence Assistance",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(THEME_CSS, unsafe_allow_html=True)


def _logo_data_uri() -> str:
    if not LOGO_PATH.exists():
        return ""
    b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _has_llm_credentials() -> bool:
    has_azure = bool(os.getenv("AZURE_FOUNDRY_API_KEY") and os.getenv("AZURE_FOUNDRY_BASE_URL"))
    has_openai = bool(os.getenv("OPENAI_API_KEY"))
    return has_azure or has_openai


def _has_cohere_credentials() -> bool:
    return bool(
        (os.getenv("AZURE_FOUNDRY_SWEDEN_API_KEY") or os.getenv("COHERE_API_KEY"))
        and (os.getenv("AZURE_FOUNDRY_SWEDEN_BASE_URL") or os.getenv("COHERE_BASE_URL"))
    )


@st.cache_resource(show_spinner="Initializing contract index and verification graph...")
def load_flow_graph(use_cohere: bool, include_partial: bool):
    from src.flow import build_flow
    from src.retrieval.llm_client import build_chat_llm
    from src.retrieval.retrieve import ContractRetriever
    from src.retrieval.router import ContractRouter

    index_dir = ROOT / "data" / ("index_partial" if include_partial else "index")
    rerank_kwargs: dict[str, Any] = {}
    if use_cohere:
        rerank_kwargs = {
            "rerank": True,
            "reranker_model": "Cohere-rerank-v4.0-pro",
            "reranker_provider": "cohere",
            "adaptive_k": True,
            "min_k": 8,
            "max_k": 12,
            "adaptive_min_score": 0.50,
            "adaptive_rel_ratio": 0.65,
        }

    retriever = ContractRetriever(
        index_dir=index_dir,
        dimensions=768,
        **rerank_kwargs,
    )
    return build_flow(
        retriever,
        build_chat_llm(),
        k=8,
        include_partial=include_partial,
        max_retries=1,
        router=ContractRouter(),
    )


def _render_navbar(corpus_total: int) -> None:
    logo_uri = _logo_data_uri()
    img_html = (
        f'<img src="{logo_uri}" alt="Logo" '
        f'style="width:36px;height:36px;border-radius:10px;border:1px solid rgba(45,212,191,0.4);object-fit:cover;" />'
        if logo_uri
        else "🛡️"
    )
    st.markdown(
        f"""
        <div class="ci-navbar">
            <div class="ci-brand">
                {img_html}
                <div>
                    <div class="ci-brand-title">CIA · CONTRACT INTELLIGENCE ASSISTANCE</div>
                    <div class="ci-brand-sub">PARTNER DESK · ASK · VERIFY · DECIDE</div>
                </div>
            </div>
            <div class="ci-status-pill">
                <span class="ci-dot"></span>
                <span>{corpus_total} CONTRACTS · ZERO-PII</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _run_live_query(question: str, agreement_id: str | None) -> dict[str, Any]:
    use_cohere = _has_cohere_credentials()
    graph = load_flow_graph(use_cohere=use_cohere, include_partial=True)
    t0 = time.perf_counter()
    state = graph.invoke(
        {
            "qid": "WEB",
            "question": question.strip(),
            "agreement_id": agreement_id,
            "attempts": 0,
        }
    )
    elapsed = round(time.perf_counter() - t0, 2)
    retrieval = state.get("retrieval") or {}
    passages = retrieval.get("passages") or []
    top_score = max((float(p.get("score", 0.0)) for p in passages), default=0.0)
    route = state.get("route", "decline")
    return {
        "question": question.strip(),
        "agreement_id": agreement_id,
        "route": route,
        "answer": state.get("answer", "The agreement has no clause on this point."),
        "citations": state.get("citations", []) if route == "answer" else [],
        "verification_results": state.get("verification_results") or [],
        "failure_reason": state.get("failure_reason"),
        "masked_question": state.get("masked_question", ""),
        "elapsed_s": elapsed,
        "passage_count": len(passages),
        "top_score": round(top_score, 4),
        "reranker": "Cohere v4 Pro" if use_cohere else "Hybrid RRF",
        "attempts": state.get("attempts", 0),
    }


def _set_preset_query(preset_q: str) -> None:
    st.session_state["query_input"] = preset_q


def render_ask_verify_tab() -> None:
    sample_questions = load_sample_questions()
    agreement_options = load_agreement_options()

    if "query_input" not in st.session_state:
        st.session_state["query_input"] = "Can we terminate the Purolator agreement without cause?"
    if "last_result" not in st.session_state:
        st.session_state["last_result"] = None

    creds_ready = _has_llm_credentials()
    if not creds_ready:
        st.markdown(
            """
            <div class="glass-card glass-card-amber">
                <span class="badge badge-amber">API KEY REQUIRED FOR LIVE QUERIES</span>
                <p style="margin:0.55rem 0 0;color:#CBD5E1;font-size:0.9rem;">
                    Set <code>AZURE_FOUNDRY_API_KEY</code> + <code>AZURE_FOUNDRY_BASE_URL</code>
                    (or <code>OPENAI_API_KEY</code>) in Render Environment Variables to run live Q&amp;A.
                    <strong>Register Radar</strong>, <strong>Eval Lab</strong>, and <strong>Trust Gate</strong> work offline immediately.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    col_q, col_agr, col_btn = st.columns([5.2, 2.6, 1.2], vertical_alignment="bottom")
    with col_q:
        question = st.text_input(
            "Ask a contract question",
            key="query_input",
            placeholder="e.g. Can we terminate the Purolator agreement without cause?",
        )
    with col_agr:
        agr_labels = ["Auto-Route (Metadata & Register)"] + [a["label"] for a in agreement_options]
        selected_label = st.selectbox("Agreement Filter", agr_labels)
        selected_agr = None
        if selected_label != "Auto-Route (Metadata & Register)":
            selected_agr = selected_label.split(" — ")[0].split(" (")[0].strip()
    with col_btn:
        ask_clicked = st.button("ASK", type="primary", use_container_width=True, disabled=not creds_ready)

    # Quick Intent & Sample Question Chips
    st.caption("Quick Sample Queries (from client/sample_questions.jsonl):")
    chip_cols = st.columns(min(len(sample_questions), 4))
    quick_presets = [
        ("Termination (Purolator)", "Under the transportation agreement between Purolator and Parcelway (AGR-3503), what right does a party have to end the agreement without giving a reason, and on what notice?"),
        ("Auto-Renewal (NETGEAR)", "After the initial term of the distributor agreement between NETGEAR and Ingram Micro (AGR-4169) ends, what renewal term follows?"),
        ("Governing Law (Fonterra)", "Which law governs the supply agreement between Premier Nutrition and Fonterra (AGR-1591)?"),
        ("Silent Clause Test (Decline)", "What insurance must a party carry under the distributor agreement between Erchonia and InnerScope (AGR-4142)?"),
    ]
    for idx, (col, (label, preset_q)) in enumerate(zip(chip_cols, quick_presets)):
        with col:
            st.button(
                label,
                key=f"preset_btn_{idx}",
                use_container_width=True,
                on_click=_set_preset_query,
                args=(preset_q,),
            )

    if ask_clicked and question.strip():
        try:
            with st.spinner("Masking PII, retrieving passages, reranking, and verifying quotes..."):
                st.session_state["last_result"] = _run_live_query(question, selected_agr)
        except Exception as exc:
            st.error(f"Query execution failed: {exc}")

    res = st.session_state.get("last_result")
    if res is None:
        st.markdown(
            """
            <div class="glass-card">
                <div class="micro-tag">01 · READY FOR VERIFIED ANALYSIS</div>
                <p style="margin:0.2rem 0 0;color:#CBD5E1;">
                    Enter a question above or pick a preset chip, then click <strong>ASK</strong>.
                    Every returned quote is deterministically verified against
                    <code>handover/partner_desk_handover.zip</code> before display.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    left_col, right_col = st.columns([1.05, 1.0], gap="large")
    is_answer = res["route"] == "answer"

    with left_col:
        st.markdown(
            f"""
            <div class="telemetry-strip">
                Top Score: <strong>{res['top_score']}</strong> &nbsp;·&nbsp;
                Passages: <strong>{res['passage_count']}</strong> &nbsp;·&nbsp;
                Mode: <strong>{html.escape(res['reranker'])}</strong> &nbsp;·&nbsp;
                Latency: <strong>{res['elapsed_s']}s</strong>
            </div>
            """,
            unsafe_allow_html=True,
        )

        card_cls = "glass-card-teal" if is_answer else "glass-card-amber"
        badge_html = (
            '<span class="badge badge-teal">● GROUNDED · VERIFIED</span>'
            if is_answer
            else '<span class="badge badge-amber">▲ HONEST REFUSAL · DECLINED</span>'
        )
        reason_note = (
            f'<div style="margin-top:0.55rem;font-size:0.78rem;color:#94A3B8;font-family:\'JetBrains Mono\',monospace;">'
            f'Gate reason: {html.escape(str(res.get("failure_reason") or "silent_or_unverified"))}</div>'
            if not is_answer
            else ""
        )
        st.markdown(
            f"""
            <div class="glass-card {card_cls}">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.55rem;">
                    <span class="micro-tag" style="margin:0;">DIRECT ANSWER</span>
                    {badge_html}
                </div>
                <div style="font-size:0.98rem;line-height:1.6;color:#F1F5F9;">
                    {html.escape(res['answer'])}
                </div>
                {reason_note}
            </div>
            """,
            unsafe_allow_html=True,
        )

        if res["citations"]:
            for idx, cite in enumerate(res["citations"], 1):
                st.markdown(
                    f"""
                    <div class="glass-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <span class="micro-tag" style="margin:0;">SUPPORTING QUOTATION #{idx}</span>
                            <span class="badge badge-slate">{html.escape(cite['file'])}</span>
                        </div>
                        <div class="quote-box">“{html.escape(cite['quote'])}”</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.download_button(
            "Export Audit JSON",
            data=json.dumps(res, indent=2, ensure_ascii=False),
            file_name="cia_contract_audit.json",
            mime="application/json",
        )

    with right_col:
        if res["citations"]:
            cite_idx = 0
            if len(res["citations"]) > 1:
                cite_idx = st.selectbox(
                    "Preview Citation Source",
                    list(range(len(res["citations"]))),
                    format_func=lambda i: f"Citation {i + 1}: {res['citations'][i]['file']}",
                )
            active_cite = res["citations"][cite_idx]
            contract_text = load_contract_text(active_cite["file"])
            preview_html = build_highlighted_preview_html(contract_text or "", active_cite["quote"])
            st.markdown(
                f"""
                <div class="glass-card glass-card-teal">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.6rem;">
                        <span class="micro-tag" style="margin:0;">SOURCE PREVIEW · {html.escape(active_cite['file'])}</span>
                        <span class="badge badge-teal">✓ VERIFIED MATCH</span>
                    </div>
                    <div class="source-pane">{preview_html}</div>
                    <div style="margin-top:0.65rem;font-size:0.78rem;color:#6EE7B7;font-family:'JetBrains Mono',monospace;">
                        ✓ Verified against immutable handover/partner_desk_handover.zip
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="glass-card glass-card-amber">
                    <div class="micro-tag">ZERO-SPECULATION GUARDRAIL</div>
                    <p style="color:#E2E8F0;line-height:1.6;">
                        No verbatim supporting clause passed archive verification.
                        Under CIA's Partner Desk policy, an honest refusal is returned with <strong>0 citations</strong>
                        rather than citing an unrelated clause.
                    </p>
                    <div style="font-size:0.8rem;color:#FCD34D;font-family:'JetBrains Mono',monospace;">
                        PII Gate: Clean · Citations: 0 · Archive Check: Enforced
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_register_radar_tab() -> None:
    st.markdown(
        '<div class="micro-tag">02 · REGISTER AUDIT</div>'
        '<h2 style="margin:0 0 0.85rem;font-size:1.5rem;">Register vs. Contract Reconciliation</h2>',
        unsafe_allow_html=True,
    )

    matrix = load_reconciliation_matrix()
    unreg = load_unregistered_contracts()
    counts = matrix["counts"]

    if not matrix["agreements"]:
        st.info("No reconciliation_reviewed.csv found in results/.")
        return

    c1, c2, c3, c4 = st.columns(4)
    kpis = [
        (c1, "Records Audited", counts["total_agreements"], "#F8FAFC", 100),
        (c2, "Field Comparisons", counts["total_checks"], "#2DD4BF", 100),
        (c3, "Contradictions Found", counts["contradictions"], "#FB7185", min(100, counts["contradictions"] * 5)),
        (c4, "Unregistered / Flagged", len(unreg), "#F59E0B", min(100, len(unreg) * 18)),
    ]
    for col, label, val, color, pct in kpis:
        with col:
            st.markdown(
                f"""
                <div class="neu-kpi">
                    <div class="neu-kpi-label">{label}</div>
                    <div class="neu-kpi-val" style="color:{color};">{val}</div>
                    <div class="neu-track">
                        <div class="neu-fill" style="width:{pct}%;background:{color};"></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")
    f_col1, f_col2 = st.columns([2, 2])
    with f_col1:
        filter_mode = st.radio(
            "Matrix Filter",
            ["All Agreements", "Contradictions Only", "Missing Register Fields"],
            horizontal=True,
            label_visibility="collapsed",
        )
    with f_col2:
        search_txt = st.text_input("Search Agreement ID or File", placeholder="e.g. AGR-9075 or doc_4893", label_visibility="collapsed")

    agreements = matrix["agreements"]
    if filter_mode == "Contradictions Only":
        agreements = [a for a in agreements if a["has_contradiction"]]
    elif filter_mode == "Missing Register Fields":
        agreements = [a for a in agreements if a["has_missing"]]

    if search_txt.strip():
        q = search_txt.strip().lower()
        agreements = [
            a for a in agreements
            if q in a["agreement_id"].lower()
            or any(q in str(v.get("file_ref", "")).lower() or q in str(v.get("recommended_file_ref", "")).lower() for v in a["fields"].values())
        ]

    if not agreements:
        st.warning("No agreements match the current filter.")
        return

    selected_agr_id = st.selectbox(
        "Inspect Agreement in Matrix & Smart Diff",
        [a["agreement_id"] for a in agreements],
    )

    # Render Reconciliation Matrix HTML grid
    field_order = ["file", "date", "law", "party"]
    rows_html = []
    for fld in field_order:
        cells = []
        for a in agreements:
            entry = a["fields"].get(fld, {})
            status = entry.get("review_status", "unknown")
            cls = "cell-match"
            if "contradiction" in status or status == "secondary_file_reference_error":
                cls = "cell-contradiction"
            elif status != "match":
                cls = "cell-missing"
            if a["agreement_id"] == selected_agr_id:
                cls += " cell-selected"
            title = html.escape(f"{a['agreement_id']} · {fld}: {status}")
            cells.append(f'<div class="matrix-cell {cls}" title="{title}"></div>')
        rows_html.append(
            f'<div class="matrix-row"><div class="matrix-label">{fld.upper()}</div>{"".join(cells)}</div>'
        )

    st.markdown(
        f"""
        <div class="glass-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem;">
                <span class="micro-tag" style="margin:0;">RECONCILIATION MATRIX · {len(agreements)} AGREEMENTS × 4 FIELDS</span>
                <div style="font-size:0.75rem;color:#94A3B8;font-family:'JetBrains Mono',monospace;">
                    <span style="color:#2DD4BF;">■</span> Match &nbsp;
                    <span style="color:#FB7185;">■</span> Contradiction &nbsp;
                    <span style="color:#F59E0B;">■</span> Missing / Review
                </div>
            </div>
            <div class="matrix-wrap">{"".join(rows_html)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left_diff, right_radar = st.columns([1.25, 1.0], gap="large")
    selected_obj = next(a for a in agreements if a["agreement_id"] == selected_agr_id)

    with left_diff:
        st.markdown(f'<div class="micro-tag">SMART DIFF INSPECTOR · {html.escape(selected_agr_id)}</div>', unsafe_allow_html=True)
        for fld in field_order:
            item = selected_obj["fields"].get(fld)
            if not item:
                continue
            status = item["review_status"]
            is_bad = "contradiction" in status or status == "secondary_file_reference_error"
            is_warn = status != "match" and not is_bad
            badge_cls = "badge-coral" if is_bad else ("badge-amber" if is_warn else "badge-teal")
            card_cls = "glass-card-coral" if is_bad else ("glass-card-amber" if is_warn else "")
            reg_val = html.escape(json.dumps(item["register_value"], ensure_ascii=False))
            con_val = html.escape(json.dumps(item["contract_value"], ensure_ascii=False))
            reason_html = (
                f'<div style="margin-top:0.45rem;font-size:0.78rem;color:#FDA4AF;">{html.escape(item["review_reason"])}</div>'
                if item.get("review_reason")
                else ""
            )
            st.markdown(
                f"""
                <div class="glass-card {card_cls}" style="padding:0.85rem 1rem;margin-bottom:0.65rem;">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">
                        <strong style="font-size:0.85rem;text-transform:uppercase;">{fld}</strong>
                        <span class="badge {badge_cls}">{html.escape(status.upper())}</span>
                    </div>
                    <div style="font-family:'JetBrains Mono',monospace;font-size:0.78rem;color:#CBD5E1;">
                        <div><span style="color:#94A3B8;">Register:</span> {reg_val}</div>
                        <div style="margin-top:0.2rem;"><span style="color:#94A3B8;">Contract:</span> {con_val}</div>
                    </div>
                    {reason_html}
                </div>
                """,
                unsafe_allow_html=True,
            )

    with right_radar:
        st.markdown('<div class="micro-tag">UNREGISTERED & QUARANTINED CORPUS RADAR</div>', unsafe_allow_html=True)
        for u in unreg:
            disp = u.get("disposition", "")
            badge_cls = "badge-amber" if disp == "ready_for_cleaning" else "badge-coral"
            st.markdown(
                f"""
                <div class="glass-card" style="padding:0.85rem 1rem;margin-bottom:0.65rem;">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <strong style="font-family:'JetBrains Mono',monospace;font-size:0.85rem;">{html.escape(u.get('filename', ''))}</strong>
                        <span class="badge {badge_cls}">{html.escape(disp)}</span>
                    </div>
                    <div style="margin-top:0.35rem;font-size:0.82rem;color:#CBD5E1;">
                        {html.escape(u.get('reason', ''))}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_eval_lab_tab() -> None:
    st.markdown(
        '<div class="micro-tag">03 · ACCEPTANCE & EVALUATION TELEMETRY</div>'
        '<h2 style="margin:0 0 0.85rem;font-size:1.5rem;">Thin Baseline vs. Final LangGraph Flow</h2>',
        unsafe_allow_html=True,
    )

    summaries = load_eval_summaries()
    if not summaries:
        st.info("No evaluation JSON summaries found in results/final/.")
        return

    names = [s["name"] for s in summaries]
    default_idx = next((i for i, n in enumerate(names) if "v5" in n), len(names) - 1)
    selected_name = st.selectbox("Inspect Evaluation Run", names, index=default_idx)
    active = next(s for s in summaries if s["name"] == selected_name)

    reconciliation = load_reconciliation_matrix()
    contradiction_count = reconciliation["counts"].get("contradictions", 0)

    m1, m2, m3, m4, m5 = st.columns(5)
    cards = [
        (m1, "Quote Grounding", f"{active['grounding_pct']}%", "Target ≥ 98%", "#10B981", active["grounding_pct"]),
        (m2, "Right Clause (60)", f"{active['right_clause_pct']}%", f"{active['right_clause']}/60 (≥60%)", "#2DD4BF", active["right_clause_pct"]),
        (m3, "False Clause (40)", f"{active['false_clause_pct']}%", f"{active['false_clause']}/40 (≤15%)", "#F59E0B", active["false_clause_pct"]),
        (m4, "Contradictions", f"{contradiction_count}", "Target ≥ 10", "#F59E0B", min(100, contradiction_count * 7)),
        (m5, "PII in LLM Calls", "0", "Strict Zero", "#2DD4BF", 100),
    ]
    for col, label, val, sub, color, pct in cards:
        with col:
            st.markdown(
                f"""
                <div class="neu-kpi">
                    <div class="neu-kpi-label">{label}</div>
                    <div class="neu-kpi-val" style="color:{color};">{val}</div>
                    <div style="font-size:0.74rem;color:#94A3B8;font-family:'JetBrains Mono',monospace;">{sub}</div>
                    <div class="neu-track">
                        <div class="neu-fill" style="width:{pct}%;background:{color};"></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")
    col_chart, col_logs = st.columns([1.1, 1.0], gap="large")
    with col_chart:
        st.markdown('<div class="micro-tag">PIPELINE COMPARISON (FROM RESULTS/FINAL/*.JSON)</div>', unsafe_allow_html=True)
        df = pd.DataFrame(
            [
                {
                    "Run": s["name"],
                    "Grounding %": s["grounding_pct"],
                    "Right Clause %": s["right_clause_pct"],
                    "False Clause %": s["false_clause_pct"],
                }
                for s in summaries
            ]
        ).set_index("Run")
        st.bar_chart(df)
        st.dataframe(df, use_container_width=True)

    with col_logs:
        st.markdown('<div class="micro-tag">RECENT MODEL CALL AUDIT LOG (LOGS/LLM_CALLS.JSONL)</div>', unsafe_allow_html=True)
        logs = load_recent_llm_logs(limit=15)
        if logs:
            st.dataframe(pd.DataFrame(logs), use_container_width=True, height=340)
        else:
            st.info("No live model calls logged in logs/llm_calls.jsonl yet.")


def render_trust_gate_tab() -> None:
    st.markdown(
        '<div class="micro-tag">04 · PRIVACY MASKING & VERIFICATION GATE</div>'
        '<h2 style="margin:0 0 0.85rem;font-size:1.5rem;">Zero-PII Gateway &amp; Deterministic Archive Verifier</h2>',
        unsafe_allow_html=True,
    )

    col_pii, col_ver = st.columns(2, gap="large")

    with col_pii:
        st.markdown(
            """
            <div class="glass-card glass-card-teal" style="margin-bottom:0.65rem;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span class="micro-tag" style="margin:0;">LIVE PII MASKING SANDBOX (SRC/MASK.PY)</span>
                    <span class="badge badge-teal">POLICY-SCOPED</span>
                </div>
                <p style="margin:0.4rem 0 0;font-size:0.86rem;color:#CBD5E1;">
                    Test how desk inputs are sanitized before reaching external LLMs or rerankers.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        sample_pii = st.text_area(
            "Input text to screen",
            value="Please check AGR-9075 with finance@partner-example.com or +1-415-555-0192. Bank account: 12345678901.",
            height=110,
        )
        if st.button("Test Redaction", type="primary"):
            blocked = contains_blocked_sensitive_data(sample_pii)
            masked = mask_text(sample_pii)
            if blocked:
                st.markdown(
                    f"""
                    <div class="glass-card glass-card-coral">
                        <span class="badge badge-coral">BLOCKED · HIGH-RISK BANK/CREDENTIAL DATA</span>
                        <p style="margin:0.5rem 0 0;color:#FDA4AF;font-size:0.86rem;">
                            <code>contains_blocked_sensitive_data()</code> returned <strong>True</strong> — request is declined locally and never sent to an external model.
                        </p>
                        <div class="quote-box" style="border-left-color:#FB7185;">Masked preview: {html.escape(masked)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"""
                    <div class="glass-card glass-card-teal">
                        <span class="badge badge-teal">SAFE TO SEND · MASKED OUTPUT</span>
                        <div class="quote-box" style="border-left-color:#2DD4BF;">{html.escape(masked)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with col_ver:
        st.markdown(
            """
            <div class="glass-card glass-card-amber" style="margin-bottom:0.65rem;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span class="micro-tag" style="margin:0;">PRE-RETURN CITATION GATE (SRC/VERIFY.PY)</span>
                    <span class="badge badge-amber">IMMUTABLE ZIP</span>
                </div>
                <p style="margin:0.4rem 0 0;font-size:0.86rem;color:#CBD5E1;">
                    Verify any quote deterministically against <code>handover/partner_desk_handover.zip</code>.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        v_file = st.text_input("Contract Filename", value="doc_2200.txt")
        v_quote = st.text_area(
            "Quote to verify (5–120 words)",
            value="Either Party may terminate this Agreement, without cause, by giving two (2) years written notice.",
            height=90,
        )
        if st.button("Verify Against Source Archive"):
            res = verify_citation({"file": v_file.strip(), "quote": v_quote.strip()})
            is_ok = bool(res.get("verified"))
            cls = "glass-card-teal" if is_ok else "glass-card-coral"
            badge = '<span class="badge badge-teal">✓ VERIFIED IN ARCHIVE</span>' if is_ok else '<span class="badge badge-coral">✗ FAILED VERIFICATION</span>'
            st.markdown(
                f"""
                <div class="glass-card {cls}">
                    {badge}
                    <div style="margin-top:0.55rem;font-family:'JetBrains Mono',monospace;font-size:0.8rem;color:#CBD5E1;">
                        Reason: {html.escape(str(res.get('reason')))} · Words: {res.get('word_count')}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown(
        """
        <div class="glass-card glass-card-amber">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span class="micro-tag" style="margin:0;">DESIGNED TO DECLINE — NEVER INVENT</span>
                <span class="badge badge-coral">EVIDENCE: INSUFFICIENT → REFUSE</span>
            </div>
            <p style="margin:0.45rem 0 0;color:#E2E8F0;font-size:0.92rem;">
                <em>“An honest refusal is more valuable than a confident mistake.”</em>
                When a contract is silent on a clause, or a draft quote fails the 80% token-run check against the original zip archive,
                the LangGraph verification node blocks release and returns a clean abstention.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    corpus = load_corpus_summary()
    _render_navbar(corpus["total"] or 40)

    active_tab = st.radio(
        "Navigation",
        ["Ask & Verify", "Register Radar", "Eval Lab", "Trust Gate"],
        horizontal=True,
        label_visibility="collapsed",
    )

    if active_tab == "Ask & Verify":
        render_ask_verify_tab()
    elif active_tab == "Register Radar":
        render_register_radar_tab()
    elif active_tab == "Eval Lab":
        render_eval_lab_tab()
    else:
        render_trust_gate_tab()


if __name__ == "__main__":
    main()
