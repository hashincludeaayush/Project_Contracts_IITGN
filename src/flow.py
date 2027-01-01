"""R6: LangGraph workflow with privacy, retrieval and citation verification."""

from __future__ import annotations

import re
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from src.retrieval.retrieve import ContractRetriever, mask_query
from src.retrieval.run import SYSTEM_PROMPT, _parse_json_reply, format_docs
from src.retrieval.llm_client import logged_chat
from src.verify import HANDOVER, verify_citation

class FlowState(TypedDict, total=False):
    qid: str
    question: str
    agreement_id: str | None
    masked_question: str
    retrieval: dict[str, Any]
    answer: str
    citations: list[dict[str, str]]
    route: str
    attempts: int
    verification_results: list[dict[str, Any]]
    verification_passed: bool
    failure_reason: str | None

def _tokens(text: str) -> list[str]:
    """Use the same alphanumeric token convention as the quote verifier."""
    return re.findall(r"[a-z0-9]+", text.lower())

def _quote_in_retrieved_passage(
    citation: dict[str, str],
    passages: list[dict[str, Any]],
) -> bool:
    """Require the complete quote to occur in a retrieved passage for that file."""
    quote_tokens = _tokens(citation["quote"])
    if not quote_tokens:
        return False

    needle = " ".join(quote_tokens)

    for passage in passages:
        if passage.get("file") != citation["file"]:
            continue

        passage_tokens = _tokens(str(passage.get("text", "")))
        if needle in " ".join(passage_tokens):
            return True

    return False

def build_flow(
    retriever: ContractRetriever,
    chat_llm: Any,
    *,
    k: int = 8,
    include_partial: bool = False,
    score_threshold: float | None = None,
    max_retries: int = 1,
    source_archive=None,
    router: Any = None,
    rerank: bool | None = None,
    adaptive_k: bool | None = None,
    rerank_pool: int | None = None,
    min_k: int | None = None,
    max_k: int | None = None,
):
    """Build and compile the contract-answer LangGraph workflow."""

    if max_retries < 0:
        raise ValueError("max_retries must be zero or greater")

    def privacy_gate(state: FlowState) -> dict:
        try:
            safe_question = mask_query(state["question"])
        except ValueError:
            return {
                "route": "decline",
                "failure_reason": "blocked_sensitive_data",
                "answer": (
                    "Sensitive bank or credential data cannot be sent "
                    "to external models."
                ),
                "citations": [],
            }

        return {"masked_question": safe_question}

    def retrieve(state: FlowState) -> dict:
        try:
            extra_kwargs: dict[str, Any] = {}
            if rerank is not None:
                extra_kwargs["rerank"] = rerank
            if adaptive_k is not None:
                extra_kwargs["adaptive_k"] = adaptive_k
            if rerank_pool is not None:
                extra_kwargs["rerank_pool"] = rerank_pool
            if min_k is not None:
                extra_kwargs["min_k"] = min_k
            if max_k is not None:
                extra_kwargs["max_k"] = max_k

            if router is not None:
                route_info = router.resolve(
                    state["masked_question"],
                    agreement_id=state.get("agreement_id"),
                )
                file_filter = route_info["candidate_files"] or None
                result = retriever.retrieve_with_audit(
                    query=state["masked_question"],
                    k=k,
                    file_filter=file_filter,
                    include_partial=include_partial,
                    score_threshold=score_threshold,
                    **extra_kwargs,
                )
            else:
                result = retriever.retrieve_with_audit(
                    query=state["masked_question"],
                    k=k,
                    include_partial=include_partial,
                    score_threshold=score_threshold,
                    **extra_kwargs,
                )
        except Exception as error:
            return {
                "route": "decline",
                "failure_reason": f"retrieval_error:{type(error).__name__}",
                "answer": "The contract search could not be completed safely.",
                "citations": [],
            }

        if result.get("failure_reason") or not result.get("passages"):
            return {
                "retrieval": result,
                "route": "decline",
                "failure_reason": result.get("failure_reason") or "no_passages",
                "answer": (
                    "No eligible contract excerpt was found to support "
                    "an answer."
                ),
                "citations": [],
            }

        return {"retrieval": result}

    def draft(state: FlowState) -> dict:
        attempts = state.get("attempts", 0) + 1
        passages = state["retrieval"]["passages"]

        retry_note = ""
        prev_checks = state.get("verification_results") or []
        if attempts > 1 and prev_checks:
            reasons = []
            for item in prev_checks:
                if not item.get("verified"):
                    src_reason = (item.get("source_verification") or {}).get("reason", "")
                    if not item.get("excerpt_match"):
                        reasons.append(f"{item.get('file')}: quote was not copied verbatim from the retrieved excerpt")
                    elif src_reason:
                        reasons.append(f"{item.get('file')}: {src_reason}")
            if reasons:
                retry_note = (
                    "\n\nPrevious draft failed quote verification ("
                    + "; ".join(reasons)
                    + "). Either copy an exact contiguous 5 to 120 word substring verbatim from the excerpts above, or return route=\"decline\" with citations=[]."
                )

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Context:\n{format_docs(passages)}"
                    f"\n\nQuestion:\n{state['masked_question']}"
                    f"{retry_note}"
                ),
            },
        ]

        try:
            raw = logged_chat("answer_r6", chat_llm, messages)
            parsed = _parse_json_reply(raw)
        except Exception as error:
            return {
                "attempts": attempts,
                "route": "decline",
                "failure_reason": f"draft_error:{type(error).__name__}",
                "answer": "A structured answer could not be generated safely.",
                "citations": [],
            }

        return {
            "attempts": attempts,
            "route": parsed["route"],
            "answer": parsed["answer"],
            "citations": parsed["citations"],
        }

    def verify(state: FlowState) -> dict:
        results = []
        passages = state["retrieval"]["passages"]

        for citation in state["citations"]:
            excerpt_match = _quote_in_retrieved_passage(
                citation, passages
            )

            if source_archive is None:
                source_result = verify_citation(citation)
            else:
                source_result = verify_citation(
                    citation, source_archive=source_archive
                )

            results.append({
                "file": citation["file"],
                "excerpt_match": excerpt_match,
                "source_verification": source_result,
                "verified": (
                    excerpt_match and source_result.get("verified") is True
                ),
            })

        all_verified = bool(results) and all(
            result["verified"] for result in results
        )

        return {
            "verification_results": results,
            "verification_passed": all_verified,
        }

    def release(state: FlowState) -> dict:
        return {
            "route": "answer",
            "failure_reason": None,
        }

    def decline(state: FlowState) -> dict:
        return {
            "route": "decline",
            "citations": [],
            "failure_reason": (
                state.get("failure_reason") or "verification_failed"
            ),
        }

    def after_retrieval(state: FlowState) -> str:
        return "draft" if state.get("route") != "decline" else "decline"

    def after_draft(state: FlowState) -> str:
        return "verify" if state.get("route") == "answer" else "decline"

    def after_verification(state: FlowState) -> str:
        if state.get("verification_passed"):
            return "release"
        if state.get("attempts", 0) <= max_retries:
            return "draft"
        return "decline"

    graph = StateGraph(FlowState)

    graph.add_node("privacy_gate", privacy_gate)
    graph.add_node("retrieve", retrieve)
    graph.add_node("draft", draft)
    graph.add_node("verify", verify)
    graph.add_node("release", release)
    graph.add_node("decline", decline)

    graph.add_edge(START, "privacy_gate")
    graph.add_conditional_edges(
        "privacy_gate",
        lambda state: (
            "retrieve" if state.get("route") != "decline" else "decline"
        ),
        {"retrieve": "retrieve", "decline": "decline"},
    )
    graph.add_conditional_edges(
        "retrieve",
        after_retrieval,
        {"draft": "draft", "decline": "decline"},
    )
    graph.add_conditional_edges(
        "draft",
        after_draft,
        {"verify": "verify", "decline": "decline"},
    )
    graph.add_conditional_edges(
        "verify",
        after_verification,
        {
            "release": "release",
            "draft": "draft",
            "decline": "decline",
        },
    )
    graph.add_edge("release", END)
    graph.add_edge("decline", END)

    return graph.compile()

def run_flow(
    qid: str,
    question: str,
    retriever: ContractRetriever,
    chat_llm: Any,
    *,
    agreement_id: str | None = None,
    **flow_options,
) -> dict:
    """Run the graph for one question and return its final state."""
    graph = build_flow(retriever, chat_llm, **flow_options)

    return graph.invoke({
        "qid": qid,
        "question": question,
        "agreement_id": agreement_id,
        "attempts": 0,
    })
