"""DataSentinel Interactive Dashboard

Streamlit web application for real-time data quality auditing, transparent scoring,
interactive rule configuration, and findings exploration with Vercel-grade dark glassmorphism.
"""

import html
import io
import json
import re
from pathlib import Path, PureWindowsPath
from typing import Dict, List, Optional

import streamlit as st

from core.analyzer import DataSentinel
from core.dashboard_helpers import (
    MAX_UPLOAD_SIZE_BYTES,
    build_download_filename,
    clear_all_rule_widget_states,
    clear_column_widget_state,
    extract_column_names,
    generate_dataset_profiles,
    generate_remediation_exports,
    get_score_color,
    neutralize_csv_formula,
    parse_rule_form_inputs,
    sanitize_markdown_text,
    validate_upload_size,
)
from core.export import report_to_json, serialize_report
from core.loader import DataSentinelError
from core.models import QualityIssue, QualityReport
from core.profiler import ColumnProfile, infer_rules_from_profiles
from core.rules import ColumnRule

# Page configuration
st.set_page_config(
    page_title="DataSentinel — Data Quality & Observability",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _render_html(html_str: str, sidebar: bool = False) -> None:
    """Renders HTML in Streamlit with strictly stripped leading whitespace on all lines.

    CRITICAL FIX: CommonMark treats lines with 4+ leading spaces as <pre><code> blocks.
    Stripping leading/trailing whitespace from every line guarantees raw HTML/SVG elements
    never render as raw code block text.
    """
    clean_lines = [line.strip() for line in html_str.splitlines() if line.strip()]
    cleaned = "\n".join(clean_lines)
    if sidebar:
        st.sidebar.markdown(cleaned, unsafe_allow_html=True)
    else:
        st.markdown(cleaned, unsafe_allow_html=True)


# Linear / Vercel-Grade Dark Glassmorphic Design System
_render_html(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');

    html, body, [class*="css"], .stMarkdown {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }

    /* Ambient deep-space canvas with 3 soft radial mesh glows */
    .stApp {
        background-color: #060913;
        background-image:
            radial-gradient(circle at 10% 8%, rgba(14, 165, 233, 0.15) 0%, transparent 45%),
            radial-gradient(circle at 90% 12%, rgba(139, 92, 246, 0.14) 0%, transparent 45%),
            radial-gradient(circle at 50% 92%, rgba(16, 185, 129, 0.12) 0%, transparent 45%);
        background-attachment: fixed;
    }

    /* Streamlit header transparency */
    header[data-testid="stHeader"] {
        background: transparent !important;
    }

    /* Sidebar polish & padding fix to avoid text clipping */
    section[data-testid="stSidebar"] {
        background-color: #090D1A !important;
        border-right: 1px solid rgba(255, 255, 255, 0.08) !important;
    }

    section[data-testid="stSidebar"] > div {
        padding: 1.5rem 1.25rem !important;
    }

    /* Glass card styling */
    .glass-card {
        background: linear-gradient(135deg, rgba(17, 24, 39, 0.72), rgba(15, 23, 42, 0.55));
        backdrop-filter: blur(20px) saturate(160%);
        -webkit-backdrop-filter: blur(20px) saturate(160%);
        border: 1px solid rgba(255, 255, 255, 0.09);
        border-radius: 16px;
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
        padding: 22px;
        transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }

    .glass-card:hover {
        transform: translateY(-3px);
        border-color: rgba(56, 189, 248, 0.45);
        box-shadow: 0 16px 48px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.15);
    }

    .metric-card {
        text-align: center;
        padding: 18px 12px;
    }

    .score-label {
        font-size: 0.76rem;
        font-weight: 700;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 1px;
        margin-bottom: 4px;
    }

    .score-subtitle {
        font-size: 0.82rem;
        color: #94A3B8;
        margin-top: 8px;
    }

    /* Hero Banner */
    .hero-container {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.72) 0%, rgba(15, 23, 42, 0.85) 100%);
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 18px;
        padding: 24px 28px;
        margin-bottom: 22px;
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        box-shadow: 0 12px 36px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.1);
    }

    .gradient-title {
        font-size: 2.2rem;
        font-weight: 800;
        margin: 0;
        padding: 0;
        background: linear-gradient(135deg, #38BDF8 0%, #818CF8 50%, #C084FC 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: -0.5px;
    }

    .hero-subtitle {
        color: #94A3B8;
        font-size: 0.95rem;
        margin: 6px 0 0 0;
    }

    .status-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(16, 185, 129, 0.12);
        border: 1px solid rgba(16, 185, 129, 0.35);
        border-radius: 9999px;
        padding: 6px 14px;
        font-size: 0.78rem;
        font-weight: 600;
        color: #34D399;
        letter-spacing: 0.3px;
    }

    .pulse-dot {
        width: 8px;
        height: 8px;
        background-color: #10B981;
        border-radius: 50%;
        box-shadow: 0 0 10px #10B981;
        animation: pulse 2s infinite;
    }

    @keyframes pulse {
        0% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.4; transform: scale(0.85); }
        100% { opacity: 1; transform: scale(1); }
    }

    .workflow-strip {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-top: 18px;
        padding-top: 16px;
        border-top: 1px solid rgba(255, 255, 255, 0.08);
        flex-wrap: wrap;
    }

    .workflow-step {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(15, 23, 42, 0.65);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 8px;
        padding: 6px 12px;
    }

    .step-num {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        font-weight: 700;
        color: #38BDF8;
        background: rgba(56, 189, 248, 0.15);
        padding: 2px 6px;
        border-radius: 4px;
    }

    .step-text {
        font-size: 0.82rem;
        font-weight: 500;
        color: #E2E8F0;
    }

    .workflow-arrow {
        color: #64748B;
        font-weight: 700;
        font-size: 0.9rem;
    }

    .rule-pill {
        background: rgba(56, 189, 248, 0.08);
        border: 1px solid rgba(56, 189, 248, 0.25);
        border-radius: 8px;
        padding: 8px 12px;
        margin-bottom: 8px;
        font-size: 0.82rem;
    }

    /* Polished Tab Pills */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: rgba(15, 23, 42, 0.65);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        padding: 6px;
    }

    .stTabs [data-baseweb="tab"] {
        height: 40px;
        border-radius: 8px;
        color: #94A3B8;
        font-weight: 500;
        font-size: 0.88rem;
        padding: 0 16px;
        border: none !important;
        background: transparent;
        transition: all 0.2s ease;
    }

    .stTabs [data-baseweb="tab"]:hover {
        color: #F8FAFC;
        background: rgba(255, 255, 255, 0.06);
    }

    .stTabs [aria-selected="true"] {
        background: rgba(56, 189, 248, 0.15) !important;
        color: #38BDF8 !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
    }

    .stTabs [data-baseweb="tab-highlight"] {
        display: none;
    }
    </style>
    """
)


def get_default_demo_path() -> Path:
    """Returns the path to the included sample.csv demo dataset."""
    demo_path = Path(__file__).resolve().parent / "sample.csv"
    return demo_path


def get_default_rules_for_dataset(column_names: List[str]) -> Dict[str, ColumnRule]:
    """Provides sensible default rules if known columns (like 'age') are detected."""
    rules: Dict[str, ColumnRule] = {}
    if "age" in column_names:
        rules["age"] = ColumnRule(
            column="age",
            data_type="int",
            min_value=0,
            max_value=120,
        )
    return rules


def run_audit(
    file_bytes: bytes,
    display_name: str,
    rules: Dict[str, ColumnRule],
) -> Optional[QualityReport]:
    """Safely executes DataSentinel analysis in memory without disk persistence.

    Ensures local file paths are not leaked and resources are cleaned up immediately.
    """
    try:
        csv_text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        st.error(
            f"**File Encoding Error:** Unable to decode '{display_name}' as UTF-8: {e}. "
            "Please ensure the file is saved with UTF-8 encoding."
        )
        return None
    except Exception as e:
        st.error(f"**File Read Error:** {e}")
        return None

    try:
        analyzer = DataSentinel(rules=rules)
        report = analyzer.analyze_stream(io.StringIO(csv_text), file_path=display_name)
        return report
    except DataSentinelError as e:
        st.error(f"**Data Validation Error:** {e}")
        return None
    except Exception as e:
        st.error(f"**Unexpected Processing Error:** {e}")
        return None


def render_sidebar(
    current_cols: List[str],
    profiles: Optional[Dict[str, ColumnProfile]] = None,
) -> Dict[str, ColumnRule]:
    """Renders the sidebar navigation, rule editor, and dataset info with stable state isolation."""
    _render_html(
        """
        <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 6px;">
            <span style="font-size: 1.8rem;">🛡️</span>
            <div>
                <div style="font-weight: 800; font-size: 1.25rem; color: #F8FAFC; letter-spacing: -0.3px;">DataSentinel</div>
                <div style="font-size: 0.72rem; color: #38BDF8; font-weight: 700; letter-spacing: 0.8px;">DATA QUALITY ENGINE</div>
            </div>
        </div>
        """,
        sidebar=True,
    )
    st.sidebar.divider()

    st.sidebar.markdown("### ⚙️ Validation Rules")
    st.sidebar.caption("Define column constraints or auto-infer expectations directly from data profiles.")

    # High-visibility primary action button right at top of rules
    if current_cols and profiles:
        if st.sidebar.button("✨ Auto-Detect & Apply Rules", type="primary", use_container_width=True):
            inferred = infer_rules_from_profiles(profiles)
            if inferred:
                st.session_state["rules"] = inferred
                clear_all_rule_widget_states(st.session_state)
                st.sidebar.success(f"Inferred and applied {len(inferred)} rule(s)!")
                st.rerun()
            else:
                st.sidebar.info("No constrained rules could be inferred from the dataset.")

    if "rules" not in st.session_state:
        st.session_state["rules"] = {}

    current_rules: Dict[str, ColumnRule] = st.session_state["rules"]

    if current_cols:
        with st.sidebar.expander("🛠️ Manual Column Rule Editor", expanded=False):
            selected_col = st.selectbox("Target Column", options=current_cols, key="rule_col_select")

            existing_rule = current_rules.get(selected_col)
            default_type_idx = 0
            if existing_rule and existing_rule.data_type == "int":
                default_type_idx = 1
            elif existing_rule and existing_rule.data_type == "float":
                default_type_idx = 2
            elif existing_rule and existing_rule.data_type == "str":
                default_type_idx = 3

            # Column-scoped widget keys prevent state bleed across columns
            type_key = f"rule_type_{selected_col}"
            has_min_key = f"rule_has_min_{selected_col}"
            min_val_key = f"rule_min_val_{selected_col}"
            has_max_key = f"rule_has_max_{selected_col}"
            max_val_key = f"rule_max_val_{selected_col}"
            has_min_len_key = f"rule_has_min_len_{selected_col}"
            min_len_key = f"rule_min_len_{selected_col}"
            has_max_len_key = f"rule_has_max_len_{selected_col}"
            max_len_key = f"rule_max_len_{selected_col}"

            rule_type = st.selectbox(
                "Data Type Check",
                options=["None (Unconstrained)", "Integer (int)", "Decimal (float)", "Text (str)"],
                index=default_type_idx,
                key=type_key,
            )

            min_val = None
            max_val = None
            has_min = False
            has_max = False
            has_min_len = False
            min_len = None
            has_max_len = False
            max_len = None

            if "Integer" in rule_type or "Decimal" in rule_type:
                col_min, col_max = st.columns(2)
                with col_min:
                    default_has_min = existing_rule.min_value is not None if existing_rule else False
                    has_min = st.checkbox("Set Min", value=default_has_min, key=has_min_key)
                    if has_min:
                        init_min = float(existing_rule.min_value) if (existing_rule and existing_rule.min_value is not None) else 0.0
                        min_val = st.number_input("Minimum", value=init_min, step=1.0, key=min_val_key)
                with col_max:
                    default_has_max = existing_rule.max_value is not None if existing_rule else False
                    has_max = st.checkbox("Set Max", value=default_has_max, key=has_max_key)
                    if has_max:
                        init_max = float(existing_rule.max_value) if (existing_rule and existing_rule.max_value is not None) else 100.0
                        max_val = st.number_input("Maximum", value=init_max, step=1.0, key=max_val_key)
            elif "Text" in rule_type:
                col_min_len, col_max_len = st.columns(2)
                with col_min_len:
                    default_has_min_len = existing_rule.min_length is not None if existing_rule else False
                    has_min_len = st.checkbox("Set Min Length", value=default_has_min_len, key=has_min_len_key)
                    if has_min_len:
                        init_min_len = int(existing_rule.min_length) if (existing_rule and existing_rule.min_length is not None) else 0
                        min_len = st.number_input("Minimum Length", min_value=0, value=init_min_len, step=1, key=min_len_key)
                with col_max_len:
                    default_has_max_len = existing_rule.max_length is not None if existing_rule else False
                    has_max_len = st.checkbox("Set Max Length", value=default_has_max_len, key=has_max_len_key)
                    if has_max_len:
                        init_max_len = int(existing_rule.max_length) if (existing_rule and existing_rule.max_length is not None) else 50
                        max_len = st.number_input("Maximum Length", min_value=0, value=init_max_len, step=1, key=max_len_key)

            c_save, c_remove = st.columns(2)
            with c_save:
                if st.button("Save Rule", use_container_width=True, type="primary"):
                    rule, err = parse_rule_form_inputs(
                        selected_col=selected_col,
                        rule_type=rule_type,
                        has_min=has_min if ("Integer" in rule_type or "Decimal" in rule_type) else False,
                        min_val=min_val,
                        has_max=has_max if ("Integer" in rule_type or "Decimal" in rule_type) else False,
                        max_val=max_val,
                        has_min_len=has_min_len if "Text" in rule_type else False,
                        min_len=min_len,
                        has_max_len=has_max_len if "Text" in rule_type else False,
                        max_len=max_len,
                    )
                    if err:
                        st.sidebar.error(err)
                    else:
                        if rule is None:
                            current_rules.pop(selected_col, None)
                        else:
                            current_rules[selected_col] = rule
                        st.session_state["rules"] = current_rules
                        st.rerun()

            with c_remove:
                if st.button("Delete Rule", use_container_width=True):
                    current_rules.pop(selected_col, None)
                    clear_column_widget_state(st.session_state, selected_col)
                    st.session_state["rules"] = current_rules
                    st.rerun()

    # Active rules display
    st.sidebar.markdown("---")
    if current_rules:
        st.sidebar.markdown("**Active Rules:**")
        for col_name, rule in current_rules.items():
            safe_col = html.escape(col_name)
            safe_desc = html.escape(rule.describe())
            _render_html(
                f"""
                <div class="rule-pill">
                    <strong style="color: #38BDF8;">{safe_col}</strong>: <span style="color: #CBD5E1;">{safe_desc}</span>
                </div>
                """,
                sidebar=True,
            )
        if st.sidebar.button("Clear All Rules", use_container_width=True):
            clear_all_rule_widget_states(st.session_state)
            st.session_state["rules"] = {}
            st.rerun()
    else:
        st.sidebar.caption("No custom rules active. All columns are evaluated on completeness & uniqueness.")

    st.sidebar.divider()
    st.sidebar.caption("DataSentinel Engine v1.0 • Built with Python & Streamlit")
    return current_rules


def render_score_card(label: str, score: Optional[float], subtitle: str, color_threshold: float = 80.0):
    """Renders a styled glassmorphic metric card with an inline SVG circular progress gauge."""
    color = get_score_color(score, color_threshold)
    safe_label = html.escape(str(label))
    safe_subtitle = html.escape(str(subtitle))
    safe_color = html.escape(str(color))

    # Safe XML identifier for SVG filter ID
    safe_id = re.sub(r"[^a-zA-Z0-9_]", "_", str(label).lower())

    radius = 44
    circumference = 276.46

    if score is not None:
        clamped_score = max(0.0, min(100.0, float(score)))
        offset = circumference * (1.0 - (clamped_score / 100.0))
        score_display = f"{score:0.1f}%"
        safe_score = html.escape(score_display)
        svg_content = f"""
            <defs>
                <filter id="glow-{safe_id}" x="-20%" y="-20%" width="140%" height="140%">
                    <feDropShadow dx="0" dy="0" stdDeviation="3.5" flood-color="{safe_color}" flood-opacity="0.6"/>
                </filter>
            </defs>
            <circle cx="55" cy="55" r="{radius}" stroke="rgba(255, 255, 255, 0.08)" stroke-width="8" fill="none" />
            <circle cx="55" cy="55" r="{radius}" stroke="{safe_color}" stroke-width="8" fill="none"
                stroke-linecap="round" stroke-dasharray="{circumference}" stroke-dashoffset="{offset:.2f}"
                transform="rotate(-90 55 55)" filter="url(#glow-{safe_id})" />
            <text x="55" y="62" text-anchor="middle" font-family="'JetBrains Mono', monospace" font-size="20" font-weight="700" fill="{safe_color}">{safe_score}</text>
        """
    else:
        svg_content = f"""
            <circle cx="55" cy="55" r="{radius}" stroke="rgba(148, 163, 184, 0.25)" stroke-width="5" fill="none"
                stroke-dasharray="6 4" />
            <text x="55" y="62" text-anchor="middle" font-family="'JetBrains Mono', monospace" font-size="18" font-weight="700" fill="#94A3B8">N/A</text>
        """

    _render_html(
        f"""
        <div class="glass-card metric-card">
            <div class="score-label">{safe_label}</div>
            <div style="display: flex; justify-content: center; align-items: center; margin: 12px 0 8px 0;">
                <svg width="110" height="110" viewBox="0 0 110 110">
                    {svg_content}
                </svg>
            </div>
            <div class="score-subtitle">{safe_subtitle}</div>
        </div>
        """
    )


def main():
    # Hero Banner with live status pill and guided 3-step workflow
    _render_html(
        """
        <div class="hero-container">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px;">
                <div>
                    <h1 class="gradient-title">🛡️ DataSentinel</h1>
                    <p class="hero-subtitle">Real-Time Data Quality Observability, Smart Profiling & Actionable Remediation Platform</p>
                </div>
                <div class="status-pill">
                    <span class="pulse-dot"></span>
                    <span>Engine Ready • Zero-Dependency Core</span>
                </div>
            </div>
            <div class="workflow-strip">
                <div class="workflow-step">
                    <span class="step-num">01</span>
                    <span class="step-text">Ingest & Profile Dataset</span>
                </div>
                <div class="workflow-arrow">→</div>
                <div class="workflow-step">
                    <span class="step-num">02</span>
                    <span class="step-text">Smart Rule Inference</span>
                </div>
                <div class="workflow-arrow">→</div>
                <div class="workflow-step">
                    <span class="step-num">03</span>
                    <span class="step-text">Audit, Gate & Quarantine</span>
                </div>
            </div>
        </div>
        """
    )

    # Dataset Source Selection
    source_choice = st.radio(
        "Choose Data Source:",
        options=["Use Included Demo (sample.csv)", "Upload CSV File"],
        horizontal=True,
    )

    file_bytes: Optional[bytes] = None
    display_name: str = ""

    if source_choice == "Use Included Demo (sample.csv)":
        demo_path = get_default_demo_path()
        if not demo_path.exists():
            st.error("Demo file `sample.csv` not found in project directory.")
            return
        with open(demo_path, "rb") as f:
            file_bytes = f.read()
        display_name = "sample.csv"
        dataset_key = "demo_sample.csv"
    else:
        uploaded_file = st.file_uploader(
            "Upload a CSV dataset",
            type=["csv"],
            help=f"Upload any standard CSV file with column headers (max {MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB).",
        )
        if uploaded_file is not None:
            size_error = validate_upload_size(uploaded_file.size)
            if size_error:
                st.error(f"**Upload Error:** {size_error}")
                return
            file_bytes = uploaded_file.getvalue()
            display_name = uploaded_file.name
            dataset_key = f"upload_{uploaded_file.name}_{len(file_bytes)}"
        else:
            dataset_key = "no_upload"

    # Reset rules when switching between distinct datasets
    if "last_dataset_key" not in st.session_state or st.session_state["last_dataset_key"] != dataset_key:
        st.session_state["last_dataset_key"] = dataset_key
        clear_all_rule_widget_states(st.session_state)
        # For demo dataset, seed default age rule; otherwise reset rules
        if source_choice == "Use Included Demo (sample.csv)":
            st.session_state["rules"] = {"age": ColumnRule(column="age", data_type="int", min_value=0, max_value=120)}
        else:
            st.session_state["rules"] = {}

    if file_bytes is None:
        # High-impact Glassmorphic Onboarding Empty State
        _render_html(
            """
            <div class="glass-card" style="margin-top: 16px; margin-bottom: 24px;">
                <h3 style="margin-top: 0; color: #F8FAFC; display: flex; align-items: center; gap: 8px;">
                    <span>👋 Welcome to DataSentinel</span>
                </h3>
                <p style="color: #94A3B8; font-size: 0.92rem; margin-bottom: 20px;">
                    Select the <strong>Included Demo (sample.csv)</strong> above or upload your own tabular CSV dataset to instantly inspect data health, infer constraints, and remediate defects.
                </p>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px;">
                    <div style="background: rgba(15, 23, 42, 0.65); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 12px; padding: 20px;">
                        <div style="font-size: 1.5rem; margin-bottom: 8px;">⚡</div>
                        <div style="font-weight: 700; color: #38BDF8; font-size: 1.0rem; margin-bottom: 6px;">Zero-Config Auto-Profiling</div>
                        <div style="font-size: 0.85rem; color: #94A3B8; line-height: 1.55;">Linear-time $O(n)$ inference detects data types and semantic patterns (emails, dates, flags) without regex backtrack risks.</div>
                    </div>
                    <div style="background: rgba(15, 23, 42, 0.65); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 12px; padding: 20px;">
                        <div style="font-size: 1.5rem; margin-bottom: 8px;">📐</div>
                        <div style="font-weight: 700; color: #818CF8; font-size: 1.0rem; margin-bottom: 6px;">Transparent 3D Scoring</div>
                        <div style="font-size: 0.85rem; color: #94A3B8; line-height: 1.55;">Explainable 35/35/30 mathematical weighting across Completeness, Validity, and Uniqueness with dynamic unconstrained normalization.</div>
                    </div>
                    <div style="background: rgba(15, 23, 42, 0.65); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 12px; padding: 20px;">
                        <div style="font-size: 1.5rem; margin-bottom: 8px;">🧹</div>
                        <div style="font-weight: 700; color: #34D399; font-size: 1.0rem; margin-bottom: 6px;">Actionable Remediation</div>
                        <div style="font-size: 0.85rem; color: #94A3B8; line-height: 1.55;">Instant clean vs. quarantine CSV split with row line tracking, rejection reasons, and automated formula injection protection.</div>
                    </div>
                </div>
            </div>
            """
        )
        return

    # Extract column names quickly from headers without auditing the full dataset twice
    detected_cols = extract_column_names(file_bytes)

    # Compute column profiles for smart recommendations and enriched column metrics
    dataset_profiles = generate_dataset_profiles(file_bytes)

    # Render sidebar with discovered columns to allow interactive rule configuration
    active_rules = render_sidebar(detected_cols, dataset_profiles)

    # Execute single audit pass with active rules
    report = run_audit(file_bytes, display_name, active_rules)

    if report is None:
        return

    st.divider()

    # Top Overview Metrics (SVG Gauges)
    clean_display = sanitize_markdown_text(display_name)
    st.subheader(f"📊 Dataset Quality Overview: `{clean_display}`")

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_score_card(
            label="Overall DQ Score",
            score=report.scores.overall,
            subtitle="Weighted Quality Score",
        )
    with m2:
        comp_label = "Completeness (35%)" if report.scores.validity is not None else "Completeness (53.8%)"
        render_score_card(
            label=comp_label,
            score=report.scores.completeness,
            subtitle=f"{report.missing_values_count} missing cells",
        )
    with m3:
        if report.scores.validity is not None:
            render_score_card(
                label="Validity (35%)",
                score=report.scores.validity,
                subtitle=f"{report.invalid_values_count} rule violations",
            )
        else:
            render_score_card(
                label="Validity (N/A)",
                score=None,
                subtitle="No validation rules evaluated",
            )
    with m4:
        uniq_label = "Uniqueness (30%)" if report.scores.validity is not None else "Uniqueness (46.2%)"
        render_score_card(
            label=uniq_label,
            score=report.scores.uniqueness,
            subtitle=f"{report.duplicate_rows_count} duplicate rows",
        )

    # Dataset metadata summary caption
    safe_col_names = [sanitize_markdown_text(c) for c in report.column_names]
    total_findings_count = report.total_issues_count if report.total_issues_count is not None else len(report.issues)
    st.caption(
        f"**Records:** {report.total_rows:,} rows • "
        f"**Columns:** {report.total_columns} ({', '.join(safe_col_names)}) • "
        f"**Total Findings:** {total_findings_count:,} issue(s)"
    )

    # Compute remediation partitioning for pipeline health bar and export
    remediation = generate_remediation_exports(file_bytes, active_rules, neutralize_formulas=True)

    # VISUAL INSIGHTS STRIP (Health Bar & Glassmorphic Analytics)
    clean_count = remediation.clean_rows_count
    quar_count = remediation.quarantined_rows_count
    total_r = remediation.total_rows
    if total_r > 0:
        clean_pct = (clean_count / total_r) * 100.0
        quar_pct = (quar_count / total_r) * 100.0
    else:
        clean_pct = 100.0
        quar_pct = 0.0

    safe_clean_count = html.escape(f"{clean_count:,}")
    safe_quar_count = html.escape(f"{quar_count:,}")
    safe_clean_pct = html.escape(f"{clean_pct:.1f}%")
    safe_quar_pct = html.escape(f"{quar_pct:.1f}%")

    _render_html(
        f"""
        <div class="glass-card" style="margin: 16px 0 20px 0; padding: 20px 24px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-wrap: wrap; gap: 8px;">
                <span style="font-weight: 700; font-size: 0.98rem; color: #F8FAFC;">🚀 Pipeline Ingestion Health</span>
                <div style="font-size: 0.85rem; display: flex; gap: 18px; font-weight: 600;">
                    <span style="color: #34D399;">● Clean Ready: <strong>{safe_clean_count}</strong> ({safe_clean_pct})</span>
                    <span style="color: #F87171;">● Quarantined: <strong>{safe_quar_count}</strong> ({safe_quar_pct})</span>
                </div>
            </div>
            <div style="width: 100%; height: 14px; background: rgba(255, 255, 255, 0.08); border-radius: 9999px; overflow: hidden; display: flex;">
                <div style="width: {clean_pct:.2f}%; background: linear-gradient(90deg, #10B981, #059669); height: 100%; box-shadow: 0 0 12px rgba(16, 185, 129, 0.4);"></div>
                <div style="width: {quar_pct:.2f}%; background: linear-gradient(90deg, #EF4444, #DC2626); height: 100%; box-shadow: 0 0 12px rgba(239, 68, 68, 0.4);"></div>
            </div>
        </div>
        """
    )

    # Side-by-side Sleek Visual Charts inside Glass Cards
    c_ch1, c_ch2 = st.columns(2)
    with c_ch1:
        # Findings by Dimension
        total_dim_findings = report.missing_values_count + report.invalid_values_count + report.duplicate_rows_count
        max_dim = max(1, report.missing_values_count, report.invalid_values_count, report.duplicate_rows_count)

        dim_rows = [
            ("Missing Cells", report.missing_values_count, "#38BDF8"),
            ("Rule Violations", report.invalid_values_count, "#F59E0B"),
            ("Duplicate Rows", report.duplicate_rows_count, "#C084FC"),
        ]

        dim_html = ""
        for name, count, bar_color in dim_rows:
            pct_bar = (count / max_dim) * 100.0 if total_dim_findings > 0 else 0.0
            safe_name = html.escape(name)
            dim_html += f"""
                <div style="margin-bottom: 12px;">
                    <div style="display: flex; justify-content: space-between; font-size: 0.83rem; margin-bottom: 4px;">
                        <span style="color: #CBD5E1; font-weight: 500;">{safe_name}</span>
                        <span style="font-family: 'JetBrains Mono', monospace; font-weight: 700; color: {bar_color};">{count:,}</span>
                    </div>
                    <div style="width: 100%; height: 8px; background: rgba(255, 255, 255, 0.08); border-radius: 9999px; overflow: hidden;">
                        <div style="width: {pct_bar:.1f}%; height: 100%; background: {bar_color}; border-radius: 9999px;"></div>
                    </div>
                </div>
            """

        _render_html(
            f"""
            <div class="glass-card" style="padding: 20px;">
                <div style="font-weight: 700; font-size: 0.95rem; color: #F8FAFC; margin-bottom: 16px;">⚠️ Findings by Dimension</div>
                {dim_html}
            </div>
            """
        )

    with c_ch2:
        # Column Completeness Breakdown
        comp_html = ""
        if report.column_summaries:
            for col, summary in list(report.column_summaries.items())[:5]:  # Top columns
                score = summary.completeness_score
                safe_col = html.escape(str(col))
                if score >= 90.0:
                    bar_c = "#10B981"
                elif score >= 75.0:
                    bar_c = "#38BDF8"
                elif score >= 50.0:
                    bar_c = "#F59E0B"
                else:
                    bar_c = "#EF4444"

                comp_html += f"""
                    <div style="margin-bottom: 10px;">
                        <div style="display: flex; justify-content: space-between; font-size: 0.82rem; margin-bottom: 4px;">
                            <span style="color: #CBD5E1; font-weight: 500;">{safe_col}</span>
                            <span style="font-family: 'JetBrains Mono', monospace; font-weight: 700; color: {bar_c};">{score:0.1f}%</span>
                        </div>
                        <div style="width: 100%; height: 8px; background: rgba(255, 255, 255, 0.08); border-radius: 9999px; overflow: hidden;">
                            <div style="width: {score:.1f}%; height: 100%; background: {bar_c}; border-radius: 9999px;"></div>
                        </div>
                    </div>
                """
        else:
            comp_html = '<div style="color: #94A3B8; font-size: 0.85rem;">No columns available to evaluate.</div>'

        _render_html(
            f"""
            <div class="glass-card" style="padding: 20px;">
                <div style="font-weight: 700; font-size: 0.95rem; color: #F8FAFC; margin-bottom: 16px;">📊 Column Completeness (%)</div>
                {comp_html}
            </div>
            """
        )

    # POLISHED 4-TAB WORKSPACE
    tab_findings, tab_columns, tab_export, tab_scoring = st.tabs([
        "🔍 Findings Explorer",
        "🧠 Column Intelligence & Profiles",
        "🧹 Quarantine & Pipeline Export",
        "📐 Scoring Formula & Audit Transparency",
    ])

    # TAB 1: Findings Explorer
    with tab_findings:
        if not report.issues:
            st.success("🎉 **No quality issues detected!** All records meet the configured quality criteria.")
        else:
            if getattr(report, "issues_truncated", False):
                st.warning(
                    f"⚠️ **Findings Capped:** Showing the first {len(report.issues):,} findings "
                    f"(out of {report.total_issues_count:,} total detected issues). "
                    "All aggregate scores and column metrics accurately reflect the complete dataset."
                )
            st.markdown(f"**Found {len(report.issues)} issue(s) across the dataset:**")

            # Interactive filtering controls
            f_col1, f_col2 = st.columns([1, 1])
            with f_col1:
                available_types = sorted(list(set(i.issue_type for i in report.issues)))
                selected_types = st.multiselect("Filter by Issue Type", options=available_types, default=available_types)
            with f_col2:
                available_cols = sorted(list(set(i.column for i in report.issues if i.column)))
                col_filter_options = ["(All Columns)"] + available_cols
                selected_col_filter = st.selectbox("Filter by Column", options=col_filter_options)

            # Filter findings
            filtered_issues = [
                i for i in report.issues
                if i.issue_type in selected_types
                and (selected_col_filter == "(All Columns)" or i.column == selected_col_filter)
            ]

            if not filtered_issues:
                st.info("No findings match the selected filters.")
            else:
                table_rows = []
                for issue in filtered_issues:
                    table_rows.append({
                        "Row Number": f"Row {issue.row_number}" if issue.row_number is not None else "Dataset",
                        "Column": neutralize_csv_formula(issue.column) if issue.column else "—",
                        "Issue Type": issue.issue_type.replace("_", " ").title(),
                        "Observed Value": neutralize_csv_formula(issue.value),
                        "Explanation": neutralize_csv_formula(issue.message),
                    })
                st.dataframe(table_rows, use_container_width=True, hide_index=True)

    # TAB 2: Column Intelligence & Profiles
    with tab_columns:
        if not report.column_summaries:
            st.info("No columns available to display.")
        else:
            st.markdown("#### 🧠 Semantic Profiling & Quality Metrics")
            st.caption("Deep inspection of data types, semantic patterns, distinct value counts, and completeness across all columns.")

            col_data = []
            for col_name, summary in report.column_summaries.items():
                prof = dataset_profiles.get(col_name) if dataset_profiles else None
                inferred_type_str = prof.inferred_type.title() if prof else "—"
                semantic_str = prof.semantic_pattern.replace('_', ' ').title() if (prof and prof.semantic_pattern) else "General"
                confidence_str = f"{prof.confidence:0.1f}%" if prof else "—"
                distinct_str = str(prof.distinct_count) if prof else "—"
                col_data.append({
                    "Column Name": neutralize_csv_formula(col_name),
                    "Inferred Type": neutralize_csv_formula(inferred_type_str),
                    "Semantic Pattern": neutralize_csv_formula(semantic_str),
                    "Confidence": confidence_str,
                    "Distinct Values": neutralize_csv_formula(distinct_str),
                    "Total Cells": summary.total_cells,
                    "Missing Cells": summary.missing_count,
                    "Completeness": f"{summary.completeness_score:0.1f}%",
                    "Invalid Values": summary.invalid_count,
                    "Active Validation Rule": summary.rule_description or "Unconstrained",
                })
            st.dataframe(col_data, use_container_width=True, hide_index=True)

    # TAB 3: Quarantine & Pipeline Export
    with tab_export:
        st.markdown("#### 📥 Pipeline Delivery & Data Remediation")
        st.write(
            "Download partitioned datasets ready for ingestion or review. "
            "Formula-like cells starting with `=`, `+`, `-`, `@`, `\\t`, `\\r` are automatically neutralized."
        )

        clean_base = PureWindowsPath(display_name).stem if display_name else "dataset"
        json_report_str = report_to_json(report, display_name=display_name)
        json_download_name = build_download_filename(display_name)

        col_exp1, col_exp2, col_exp3 = st.columns(3)
        with col_exp1:
            _render_html(
                f"""
                <div class="glass-card" style="text-align: center; height: 100%;">
                    <div style="font-size: 1.6rem; margin-bottom: 6px;">🟢</div>
                    <div style="font-weight: 700; color: #34D399; font-size: 1.05rem;">Production-Ready Clean CSV</div>
                    <div style="font-size: 0.82rem; color: #94A3B8; margin: 6px 0 14px 0;">All missing, invalid, and duplicate rows removed. Safe for pipeline ingestion.</div>
                    <div style="font-family: 'JetBrains Mono', monospace; font-size: 1.25rem; font-weight: 700; color: #F8FAFC; margin-bottom: 12px;">{remediation.clean_rows_count:,} / {remediation.total_rows:,} rows</div>
                </div>
                """
            )
            st.download_button(
                label="⬇️ Download Clean CSV",
                data=remediation.clean_csv,
                file_name=f"datasentinel_clean_{clean_base}.csv",
                mime="text/csv",
                key="btn_download_clean_csv",
                use_container_width=True,
                type="primary",
            )

        with col_exp2:
            _render_html(
                f"""
                <div class="glass-card" style="text-align: center; height: 100%;">
                    <div style="font-size: 1.6rem; margin-bottom: 6px;">🔴</div>
                    <div style="font-weight: 700; color: #F87171; font-size: 1.05rem;">Quarantined Rows CSV</div>
                    <div style="font-size: 0.82rem; color: #94A3B8; margin: 6px 0 14px 0;">Contains all rejected rows annotated with line numbers & rejection reasons.</div>
                    <div style="font-family: 'JetBrains Mono', monospace; font-size: 1.25rem; font-weight: 700; color: #F8FAFC; margin-bottom: 12px;">{remediation.quarantined_rows_count:,} / {remediation.total_rows:,} rows</div>
                </div>
                """
            )
            st.download_button(
                label="⬇️ Download Quarantine CSV",
                data=remediation.quarantine_csv,
                file_name=f"datasentinel_quarantine_{clean_base}.csv",
                mime="text/csv",
                key="btn_download_quarantine_csv",
                use_container_width=True,
            )

        with col_exp3:
            _render_html(
                f"""
                <div class="glass-card" style="text-align: center; height: 100%;">
                    <div style="font-size: 1.6rem; margin-bottom: 6px;">📄</div>
                    <div style="font-weight: 700; color: #38BDF8; font-size: 1.05rem;">Sanitized Quality Report</div>
                    <div style="font-size: 0.82rem; color: #94A3B8; margin: 6px 0 14px 0;">Complete evaluation in JSON format with confidential system paths stripped.</div>
                    <div style="font-family: 'JetBrains Mono', monospace; font-size: 1.25rem; font-weight: 700; color: #F8FAFC; margin-bottom: 12px;">{total_findings_count:,} findings</div>
                </div>
                """
            )
            st.download_button(
                label="⬇️ Download Report (JSON)",
                data=json_report_str,
                file_name=json_download_name,
                mime="application/json",
                key="btn_download_json_report",
                use_container_width=True,
            )

        with st.expander("Preview Sanitized JSON Report", expanded=False):
            st.json(json.loads(json_report_str))

        st.divider()
        st.markdown("#### ⚡ CI/CD Automated Quality Gate")
        st.write("Enforce this exact quality gate in your automated deployment or ETL pipeline using the DataSentinel CLI:")
        st.code(
            f"python main.py {clean_base}.csv --min-score 85.0",
            language="bash",
        )
        st.caption(
            "• Exits with code `0` if overall score meets or exceeds the required threshold.\n"
            "• Exits with code `2` if quality gate fails, halting downstream pipelines before bad data reaches production."
        )

    # TAB 4: Scoring Formula & Audit Transparency
    with tab_scoring:
        st.markdown("#### 📐 Transparent Scoring Methodology")
        st.write(
            "DataSentinel employs an explainable, heuristic scoring framework designed for clear data observability. "
            "No unearned points are awarded to unvalidated datasets."
        )

        st.markdown(
            r"""
            **Overall Data Quality Formula:**
            - **When Validity is measured ($T_{eval} > 0$):**
              $$Score_{overall} = (0.35 \times Completeness) + (0.35 \times Validity) + (0.30 \times Uniqueness)$$
            - **When Validity is not evaluated ($0$ constrained rules configured):**
              $$Score_{overall} = \frac{(0.35 \times Completeness) + (0.30 \times Uniqueness)}{0.65}$$
              *(Dynamically reweighted to $53.85\%$ Completeness and $46.15\%$ Uniqueness).*

            ---

            **Dimension Definitions:**
            - **Completeness ($S_c$)**: $\frac{\text{Total Cells} - \text{Missing Cells}}{\text{Total Cells}} \times 100$. Blank and whitespace-only cells count as missing.
            - **Validity ($S_v$)**: $\frac{\text{Evaluated Cells} - \text{Invalid Cells}}{\text{Evaluated Cells}} \times 100$. Evaluated on columns with configured rules. When no constrained rules are configured, validity is reported as $\text{N/A}$ without awarding arbitrary baseline points.
            - **Uniqueness ($S_u$)**: $\frac{\text{Total Rows} - \text{Duplicate Rows}}{\text{Total Rows}} \times 100$. The first occurrence of a record is unique; subsequent identical rows increment the duplicate count.
            - **Empty Datasets**: An empty dataset or header-only file receives $0.0\%$ across all dimensions, with validity reported as $\text{N/A}$.

            *Note: This is DataSentinel's heuristic quality model designed for clear observability, not an arbitrary industry standard.*
            """
        )


if __name__ == "__main__":
    main()
