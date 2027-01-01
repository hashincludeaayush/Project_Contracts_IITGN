"""Dark cosmic neumorphism + frosted glassmorphism CSS theme (v3)."""

THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --bg-base: #0B111E;
    --bg-deep: #070B14;
    --glass-bg: rgba(17, 27, 46, 0.68);
    --glass-bg-strong: rgba(14, 22, 38, 0.84);
    --neu-surface: #0E1626;
    --neu-shadow-dark: rgba(4, 7, 14, 0.88);
    --neu-shadow-light: rgba(255, 255, 255, 0.045);
    --border-glass: rgba(255, 255, 255, 0.09);
    --teal: #2DD4BF;
    --emerald: #10B981;
    --amber: #F59E0B;
    --coral: #FB7185;
    --text-primary: #F1F5F9;
    --text-muted: #94A3B8;
}

/* Global canvas */
.stApp {
    background:
        radial-gradient(circle at 14% 12%, rgba(45, 212, 191, 0.10), transparent 36%),
        radial-gradient(circle at 86% 18%, rgba(245, 158, 11, 0.08), transparent 34%),
        radial-gradient(circle at 50% 90%, rgba(16, 185, 129, 0.06), transparent 42%),
        linear-gradient(165deg, #070B14 0%, #0B111E 55%, #0D1626 100%) !important;
    color: var(--text-primary);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

header[data-testid="stHeader"] {
    background: transparent !important;
}
#MainMenu, footer, .stDeployButton {
    visibility: hidden !important;
    display: none !important;
}
.block-container {
    padding-top: 1.25rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1320px !important;
}

/* Frosted Glass Navbar */
.ci-navbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.75rem 1.25rem;
    margin-bottom: 1.15rem;
    background: var(--glass-bg-strong);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid var(--border-glass);
    border-radius: 18px;
    box-shadow: 0 12px 32px rgba(3, 6, 12, 0.55), inset 0 1px 0 rgba(255,255,255,0.06);
}
.ci-brand {
    display: flex;
    align-items: center;
    gap: 0.75rem;
}
.ci-brand-title {
    font-size: 1.02rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #F8FAFC;
    margin: 0;
}
.ci-brand-sub {
    font-size: 0.72rem;
    font-family: 'JetBrains Mono', monospace;
    color: var(--teal);
    letter-spacing: 0.05em;
}
.ci-status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.4rem 0.9rem;
    border-radius: 999px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    color: #A7F3D0;
    background: rgba(16, 185, 129, 0.10);
    border: 1px solid rgba(45, 212, 191, 0.28);
    box-shadow: inset 2px 2px 6px rgba(3, 6, 12, 0.6);
}
.ci-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--emerald);
    box-shadow: 0 0 8px var(--emerald);
    display: inline-block;
}

/* Neumorphic Segmented Radio Tabs */
div[data-testid="stRadio"] > div {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    background: var(--bg-deep);
    padding: 0.42rem;
    border-radius: 16px;
    border: 1px solid rgba(255,255,255,0.05);
    box-shadow: inset 5px 5px 12px var(--neu-shadow-dark), inset -3px -3px 8px var(--neu-shadow-light);
    margin-bottom: 1.1rem;
}
div[data-testid="stRadio"] label {
    background: transparent !important;
    border-radius: 12px !important;
    padding: 0.45rem 1.05rem !important;
    border: 1px solid transparent !important;
    transition: all 0.18s ease;
    cursor: pointer;
}
div[data-testid="stRadio"] label:has(input:checked) {
    background: linear-gradient(145deg, rgba(23, 37, 61, 0.95), rgba(13, 21, 36, 0.95)) !important;
    border: 1px solid rgba(45, 212, 191, 0.45) !important;
    box-shadow: 4px 4px 10px var(--neu-shadow-dark), -2px -2px 6px var(--neu-shadow-light), 0 0 14px rgba(45, 212, 191, 0.14);
}
div[data-testid="stRadio"] label p {
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    color: #E2E8F0 !important;
}

/* Recessed Neumorphic Inputs */
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea,
div[data-testid="stSelectbox"] > div > div {
    background: var(--bg-deep) !important;
    color: var(--text-primary) !important;
    border: 1px solid rgba(255, 255, 255, 0.07) !important;
    border-radius: 14px !important;
    box-shadow: inset 4px 4px 10px var(--neu-shadow-dark), inset -2px -2px 6px var(--neu-shadow-light) !important;
}
div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {
    border-color: rgba(45, 212, 191, 0.55) !important;
    box-shadow: inset 4px 4px 10px var(--neu-shadow-dark), 0 0 0 2px rgba(45, 212, 191, 0.18) !important;
}

/* Tactile Neumorphic Buttons */
div[data-testid="stButton"] > button,
div[data-testid="stDownloadButton"] > button {
    border-radius: 12px !important;
    font-weight: 600 !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    background: linear-gradient(145deg, #131E33, #0B1220) !important;
    color: #E2E8F0 !important;
    box-shadow: 5px 5px 12px var(--neu-shadow-dark), -3px -3px 8px var(--neu-shadow-light) !important;
    transition: all 0.16s ease !important;
}
div[data-testid="stButton"] > button:hover,
div[data-testid="stDownloadButton"] > button:hover {
    border-color: rgba(45, 212, 191, 0.45) !important;
    color: #FFFFFF !important;
    transform: translateY(-1px);
}
div[data-testid="stButton"] > button[kind="primary"] {
    background: linear-gradient(135deg, #10B981, #0D9488) !important;
    color: #04120E !important;
    border: 1px solid rgba(167, 243, 208, 0.4) !important;
    box-shadow: 0 6px 20px rgba(16, 185, 129, 0.28), 4px 4px 10px var(--neu-shadow-dark) !important;
}

/* Frosted Glass Cards */
.glass-card {
    background: var(--glass-bg);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--border-glass);
    border-radius: 18px;
    padding: 1.2rem 1.3rem;
    margin-bottom: 1rem;
    box-shadow: 0 14px 36px rgba(3, 6, 12, 0.50), inset 0 1px 0 rgba(255,255,255,0.06);
}
.glass-card-teal {
    border-color: rgba(45, 212, 191, 0.34);
    box-shadow: 0 14px 36px rgba(3, 6, 12, 0.55), 0 0 24px rgba(45, 212, 191, 0.08), inset 0 1px 0 rgba(45, 212, 191, 0.14);
}
.glass-card-amber {
    border-color: rgba(245, 158, 11, 0.36);
    box-shadow: 0 14px 36px rgba(3, 6, 12, 0.55), 0 0 24px rgba(245, 158, 11, 0.08), inset 0 1px 0 rgba(245, 158, 11, 0.14);
}
.glass-card-coral {
    border-color: rgba(251, 113, 133, 0.38);
    box-shadow: 0 14px 36px rgba(3, 6, 12, 0.55), 0 0 22px rgba(251, 113, 133, 0.08), inset 0 1px 0 rgba(251, 113, 133, 0.14);
}

/* Neumorphic KPI Wells */
.neu-kpi {
    background: linear-gradient(145deg, #10192B, #09101D);
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 16px;
    padding: 1rem 1.15rem;
    box-shadow: 6px 6px 14px var(--neu-shadow-dark), -3px -3px 8px var(--neu-shadow-light);
}
.neu-kpi-val {
    font-size: 1.85rem;
    font-weight: 700;
    line-height: 1.15;
    margin: 0.2rem 0;
}
.neu-kpi-label {
    font-size: 0.76rem;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--text-muted);
    font-family: 'JetBrains Mono', monospace;
}
.neu-track {
    width: 100%;
    height: 8px;
    border-radius: 999px;
    background: #060A12;
    box-shadow: inset 2px 2px 5px #020408, inset -1px -1px 3px rgba(255,255,255,0.04);
    overflow: hidden;
    margin-top: 0.55rem;
}
.neu-fill {
    height: 100%;
    border-radius: 999px;
}

/* Badges & Telemetry */
.badge {
    display: inline-block;
    padding: 0.22rem 0.65rem;
    border-radius: 999px;
    font-size: 0.72rem;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
    letter-spacing: 0.05em;
}
.badge-teal { background: rgba(45, 212, 191, 0.14); color: #5EEAD4; border: 1px solid rgba(45, 212, 191, 0.35); }
.badge-amber { background: rgba(245, 158, 11, 0.14); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.35); }
.badge-coral { background: rgba(251, 113, 133, 0.14); color: #FDA4AF; border: 1px solid rgba(251, 113, 133, 0.38); }
.badge-slate { background: rgba(148, 163, 184, 0.14); color: #CBD5E1; border: 1px solid rgba(148, 163, 184, 0.28); }

.telemetry-strip {
    background: #070B14;
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 12px;
    padding: 0.5rem 0.85rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.76rem;
    color: #94A3B8;
    box-shadow: inset 3px 3px 8px var(--neu-shadow-dark);
    margin-bottom: 0.85rem;
}

.quote-box {
    background: rgba(7, 11, 20, 0.72);
    border-left: 3px solid var(--amber);
    border-radius: 0 12px 12px 0;
    padding: 0.85rem 1rem;
    margin-top: 0.65rem;
    font-size: 0.92rem;
    line-height: 1.55;
    color: #E2E8F0;
}

/* Source Preview Pane */
.source-pane {
    background: #070B14;
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 14px;
    padding: 1rem 1.1rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.80rem;
    line-height: 1.6;
    color: #CBD5E1;
    max-height: 410px;
    overflow-y: auto;
    white-space: pre-wrap;
    box-shadow: inset 4px 4px 12px rgba(2, 4, 9, 0.9);
}
.source-highlight {
    background: rgba(16, 185, 129, 0.18);
    border-left: 3px solid var(--teal);
    color: #ECFDF5;
    padding: 0.18rem 0.35rem;
    border-radius: 4px;
    display: inline;
}

/* Reconciliation Matrix Grid */
.matrix-wrap {
    overflow-x: auto;
    padding: 0.5rem 0;
}
.matrix-row {
    display: flex;
    align-items: center;
    gap: 5px;
    margin-bottom: 5px;
}
.matrix-label {
    width: 72px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    color: var(--text-muted);
    flex-shrink: 0;
}
.matrix-cell {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    flex-shrink: 0;
    box-shadow: 2px 2px 4px rgba(2,4,9,0.7), inset 0 1px 0 rgba(255,255,255,0.12);
}
.cell-match { background: rgba(45, 212, 191, 0.62); border: 1px solid rgba(45, 212, 191, 0.85); }
.cell-contradiction { background: rgba(251, 113, 133, 0.72); border: 1px solid rgba(251, 113, 133, 0.95); }
.cell-missing { background: rgba(245, 158, 11, 0.58); border: 1px solid rgba(245, 158, 11, 0.85); }
.cell-selected { outline: 2px solid #FDE047; outline-offset: 1px; }

.micro-tag {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.08em;
    color: var(--amber);
    text-transform: uppercase;
    margin-bottom: 0.25rem;
}
</style>
"""
