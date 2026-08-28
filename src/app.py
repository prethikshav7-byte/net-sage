"""
NetSage AI — Main Streamlit Application
Human-in-the-loop AI troubleshooting assistant for Cisco-style lab networks.

Multi-page application:
  🔍 Diagnose — Interactive troubleshooting workflow
  📊 Dashboard — Analytics and evaluation metrics
  📋 Responsible AI Log — Human correction records
  🧪 Evaluation — Batch evaluation pipeline
"""

import sys
import os
import json
import streamlit as st
import pandas as pd
from datetime import datetime
from pathlib import Path

# Add project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "dashboard"))

from utils import (
    load_cases, get_case_by_id, load_responsible_ai_log,
    load_diagnosis_results, log_diagnosis_result, log_responsible_ai,
    LOGS_DIR, OUTPUTS_DIR
)
from rule_checker import RuleChecker, format_check_results
from ai_diagnosis import diagnose, generate_hypotheses, recommend_next_command, is_api_configured
from hypothesis_engine import HypothesisEngine
from diagnostic_path import DiagnosticPath
from evaluator import run_full_evaluation, compute_metrics
from dashboard import (
    create_cases_by_category_chart,
    create_severity_distribution_chart,
    create_osi_layer_chart,
    create_ai_agreement_chart,
    create_confidence_distribution_chart,
    create_rule_checker_chart,
    create_accuracy_by_category_chart,
    create_responsible_ai_chart,
    compute_dashboard_metrics,
    COLORS
)

# ---------------------------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="NetSage AI — Network Troubleshooting Assistant",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    /* Import Google Font */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    /* Global styles */
    .stApp {
        font-family: 'Inter', sans-serif;
    }

    /* Header gradient */
    .main-header {
        background: linear-gradient(135deg, #00bceb 0%, #0070d2 50%, #6abf4b 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-size: 2.5rem;
        font-weight: 700;
        margin-bottom: 0;
        line-height: 1.2;
    }

    .sub-header {
        color: #8b949e;
        font-size: 1.1rem;
        font-weight: 300;
        margin-top: 0;
        margin-bottom: 2rem;
    }

    /* Metric cards */
    .metric-card {
        background: linear-gradient(135deg, #161b22 0%, #1c2333 100%);
        border: 1px solid #30363d;
        border-radius: 12px;
        padding: 1.25rem;
        text-align: center;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 20px rgba(0, 188, 235, 0.15);
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 700;
        color: #00bceb;
        line-height: 1;
    }
    .metric-label {
        font-size: 0.8rem;
        color: #8b949e;
        margin-top: 0.4rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    /* Status badges */
    .badge-pass {
        background: rgba(106, 191, 75, 0.15);
        color: #6abf4b;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-weight: 600;
        font-size: 0.85rem;
        display: inline-block;
    }
    .badge-fail {
        background: rgba(231, 76, 60, 0.15);
        color: #e74c3c;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-weight: 600;
        font-size: 0.85rem;
        display: inline-block;
    }
    .badge-info {
        background: rgba(0, 188, 235, 0.15);
        color: #00bceb;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-weight: 600;
        font-size: 0.85rem;
        display: inline-block;
    }
    .badge-warning {
        background: rgba(255, 204, 0, 0.15);
        color: #ffcc00;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-weight: 600;
        font-size: 0.85rem;
        display: inline-block;
    }

    /* Evidence box */
    .evidence-box {
        background: #161b22;
        border: 1px solid #30363d;
        border-left: 4px solid #00bceb;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
        font-family: 'Courier New', monospace;
        font-size: 0.85rem;
        white-space: pre-wrap;
        overflow-x: auto;
    }

    /* Hypothesis cards */
    .hypothesis-card {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 10px;
        padding: 1rem;
        margin: 0.75rem 0;
    }
    .hypothesis-card.active {
        border-left: 4px solid #00bceb;
    }
    .hypothesis-card.rejected {
        border-left: 4px solid #e74c3c;
        opacity: 0.7;
    }

    /* Fix steps */
    .fix-step {
        background: rgba(106, 191, 75, 0.08);
        border-left: 3px solid #6abf4b;
        padding: 0.5rem 1rem;
        margin: 0.3rem 0;
        border-radius: 0 6px 6px 0;
        font-family: 'Courier New', monospace;
        font-size: 0.9rem;
    }

    /* Sidebar styling */
    .sidebar-section {
        padding: 0.5rem 0;
        border-bottom: 1px solid #30363d;
    }

    /* Divider */
    .divider {
        border: none;
        border-top: 1px solid #30363d;
        margin: 1.5rem 0;
    }

    /* Hide streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Session State Initialization
# ---------------------------------------------------------------------------
def init_session_state():
    defaults = {
        "current_page": "diagnose",
        "selected_case": None,
        "diagnosis_result": None,
        "hypothesis_engine": None,
        "diagnostic_path": None,
        "rule_check_results": None,
        "human_review_done": False,
        "additional_evidence": "",
        "diagnosis_history": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

init_session_state()


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
def render_sidebar():
    with st.sidebar:
        st.markdown('<p class="main-header" style="font-size:1.8rem;">🌐 NetSage AI</p>', unsafe_allow_html=True)
        st.markdown('<p class="sub-header" style="font-size:0.9rem;">AI Network Troubleshooting</p>', unsafe_allow_html=True)

        st.markdown("---")

        # Navigation
        page = st.radio(
            "Navigation",
            ["🔍 Diagnose", "📊 Dashboard", "📋 Responsible AI Log", "🧪 Evaluation"],
            label_visibility="collapsed",
        )

        page_map = {
            "🔍 Diagnose": "diagnose",
            "📊 Dashboard": "dashboard",
            "📋 Responsible AI Log": "responsible_ai",
            "🧪 Evaluation": "evaluation",
        }
        st.session_state["current_page"] = page_map[page]

        st.markdown("---")

        # Read the current key from disk (.env or .env.example) first
        disk_key = ""
        try:
            env_path = Path(__file__).resolve().parent.parent / ".env"
            if env_path.exists():
                with open(env_path, "r") as f:
                    for line in f:
                        if line.strip().startswith("GEMINI_API_KEY="):
                            val = line.split("=")[1].strip()
                            if val and val != "your_gemini_api_key_here":
                                disk_key = val
            if not disk_key:
                env_ex_path = Path(__file__).resolve().parent.parent / ".env.example"
                if env_ex_path.exists():
                    with open(env_ex_path, "r") as f:
                        for line in f:
                            if line.strip().startswith("GEMINI_API_KEY="):
                                val = line.split("=")[1].strip()
                                if val and val != "your_gemini_api_key_here":
                                    disk_key = val
        except Exception:
            pass

        # Sync disk key with session state
        if disk_key:
            if "gemini_api_key" not in st.session_state or st.session_state["gemini_api_key"] != disk_key:
                st.session_state["gemini_api_key"] = disk_key

        # API Status & Input
        st.markdown("**API Settings**")
        api_key_input = st.text_input(
            "Gemini API Key:",
            type="password",
            value=st.session_state.get("gemini_api_key", ""),
            placeholder="Paste Gemini API key here...",
            help="Your API key will be used for LLM queries and saved in a local .env file"
        )
        if api_key_input:
            st.session_state["gemini_api_key"] = api_key_input
            # Auto-save to .env so the user doesn't have to keep pasting it
            try:
                env_path = Path(__file__).resolve().parent.parent / ".env"
                should_write = True
                if env_path.exists():
                    with open(env_path, "r") as f:
                        content = f.read()
                        if api_key_input in content:
                            should_write = False
                if should_write:
                    with open(env_path, "w") as f:
                        f.write(f"GEMINI_API_KEY={api_key_input}\n")
            except Exception:
                pass

        configured, msg = is_api_configured()
        if configured:
            st.markdown(f'<span class="badge-pass">✓ API Connected</span>', unsafe_allow_html=True)
            st.caption(msg)
        else:
            st.markdown(f'<span class="badge-fail">✗ API Not Configured</span>', unsafe_allow_html=True)
            st.caption(msg)

        # Dataset info
        try:
            cases_df = load_cases()
            st.markdown(f"**Dataset:** {len(cases_df)} cases loaded")
            st.markdown(f"**Categories:** {cases_df['category'].nunique()}")
        except Exception:
            st.markdown('<span class="badge-fail">Dataset not found</span>', unsafe_allow_html=True)

        st.markdown("---")
        st.caption("NetSage AI v1.0")
        st.caption("Human-in-the-Loop Diagnosis")

render_sidebar()


# ---------------------------------------------------------------------------
# Page: DIAGNOSE
# ---------------------------------------------------------------------------
def render_diagnose_page():
    st.markdown('<h1 class="main-header">🔍 Network Diagnosis</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Evidence-driven adaptive troubleshooting with counter-hypothesis testing</p>', unsafe_allow_html=True)

    # ---- Step 1: Case Selection ----
    st.markdown("### 📂 Step 1: Select or Enter a Case")

    tab_select, tab_custom = st.tabs(["Select from Dataset", "Enter Custom Case"])

    with tab_select:
        try:
            cases_df = load_cases()
            case_options = [
                f"{row['case_id']} — [{row['category']}] {row['symptom'][:80]}..."
                for _, row in cases_df.iterrows()
            ]
            selected_idx = st.selectbox(
                "Choose a troubleshooting case:",
                range(len(case_options)),
                format_func=lambda i: case_options[i],
                key="case_selector"
            )

            if st.button("📋 Load Case", type="primary", key="load_case_btn"):
                case = cases_df.iloc[selected_idx].to_dict()
                st.session_state["selected_case"] = case
                st.session_state["diagnosis_result"] = None
                st.session_state["rule_check_results"] = None
                st.session_state["human_review_done"] = False
                st.session_state["additional_evidence"] = ""
                st.session_state["hypothesis_engine"] = None
                st.session_state["diagnostic_path"] = None
                st.rerun()

        except Exception as e:
            st.error(f"Error loading cases: {e}")

    with tab_custom:
        with st.form("custom_case_form"):
            symptom = st.text_area("Symptom / Problem Description:", height=80,
                                    placeholder="e.g., PC1 cannot ping PC2 across VLANs...")
            topology = st.text_input("Topology Description:",
                                      placeholder="e.g., Two switches connected via trunk link...")
            pt_notes = st.text_area("Packet Tracer Notes:", height=60,
                                     placeholder="e.g., Ping from PC1 to PC2 fails...")
            show_outputs = st.text_area("Show Command Outputs:", height=200,
                                         placeholder="Paste show command outputs here...")

            submitted = st.form_submit_button("🔎 Use This Case", type="primary")
            if submitted and symptom:
                st.session_state["selected_case"] = {
                    "case_id": "CUSTOM",
                    "category": "Custom",
                    "symptom": symptom,
                    "topology": topology,
                    "packet_tracer_notes": pt_notes,
                    "show_outputs": show_outputs,
                    "expected_fault": "",
                    "osi_layer": "",
                    "severity": "",
                    "expected_next_command": "",
                    "expected_fix": "",
                }
                st.session_state["diagnosis_result"] = None
                st.session_state["rule_check_results"] = None
                st.session_state["human_review_done"] = False
                st.rerun()

    # ---- Display loaded case ----
    case = st.session_state.get("selected_case")
    if not case:
        st.info("👆 Select a case from the dataset or enter a custom case to begin.")
        return

    st.markdown("---")

    # Case Summary
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value">{case.get('case_id', 'N/A')}</div>
            <div class="metric-label">Case ID</div>
        </div>""", unsafe_allow_html=True)
    with col2:
        cat = case.get('category', 'N/A')
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value" style="font-size:1.5rem;">{cat}</div>
            <div class="metric-label">Category</div>
        </div>""", unsafe_allow_html=True)
    with col3:
        sev = case.get('severity', 'N/A')
        sev_color = {"High": "#e74c3c", "Medium": "#f59e0b", "Low": "#6abf4b"}.get(sev, "#8b949e")
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value" style="color:{sev_color};font-size:1.5rem;">{sev}</div>
            <div class="metric-label">Severity</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("")

    # Evidence display
    with st.expander("📝 Symptom & Evidence", expanded=True):
        st.markdown(f"**Symptom:** {case.get('symptom', 'N/A')}")
        st.markdown(f"**Topology:** {case.get('topology', 'N/A')}")
        if case.get("packet_tracer_notes"):
            st.markdown(f"**Packet Tracer Notes:** {case['packet_tracer_notes']}")
        if case.get("show_outputs"):
            st.markdown("**Show Command Outputs:**")
            st.code(case["show_outputs"], language="text")

    # ---- Step 2: Rule Checker ----
    st.markdown("### 🔧 Step 2: Deterministic Rule Checker")

    if st.button("▶️ Run Rule Checker", key="run_checker_btn"):
        checker = RuleChecker()
        results = checker.run_all_checks(case)
        st.session_state["rule_check_results"] = results

    if st.session_state.get("rule_check_results"):
        results = st.session_state["rule_check_results"]
        for r in results:
            if r["passed"]:
                st.markdown(f'<div style="margin:4px 0;"><span class="badge-pass">✅ PASS</span> <strong>{r["check"]}</strong>: {r["details"]}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div style="margin:4px 0;"><span class="badge-fail">❌ FAIL</span> <strong>{r["check"]}</strong>: {r["details"]}</div>', unsafe_allow_html=True)

    # ---- Step 3: AI Diagnosis ----
    st.markdown("### 🤖 Step 3: AI Diagnosis & Hypothesis Analysis")

    col_diag1, col_diag2 = st.columns(2)
    with col_diag1:
        run_diagnosis = st.button("🧠 Run AI Diagnosis", type="primary", key="run_diag_btn")
    with col_diag2:
        run_hypotheses = st.button("🔬 Generate Hypotheses", key="run_hyp_btn")

    if run_diagnosis:
        configured, msg = is_api_configured()
        if not configured:
            st.error(f"⚠️ {msg}")
        else:
            with st.spinner("🧠 NetSage AI is analyzing the case..."):
                additional = st.session_state.get("additional_evidence", "")
                result = diagnose(case, additional_evidence=additional)
                st.session_state["diagnosis_result"] = result

                # Initialize diagnostic path
                diag_path = DiagnosticPath(case)
                diag_path.initialize(result)
                st.session_state["diagnostic_path"] = diag_path

                # Load hypotheses into engine
                engine = HypothesisEngine()
                engine.load_from_ai_response(result)
                st.session_state["hypothesis_engine"] = engine

            st.rerun()

    if run_hypotheses:
        configured, msg = is_api_configured()
        if not configured:
            st.error(f"⚠️ {msg}")
        else:
            with st.spinner("🔬 Generating competing hypotheses..."):
                hyp_result = generate_hypotheses(case)
                if not hyp_result.get("_error"):
                    engine = st.session_state.get("hypothesis_engine") or HypothesisEngine()
                    engine.load_from_ai_response(hyp_result)
                    st.session_state["hypothesis_engine"] = engine
                    st.success("Hypotheses generated successfully!")
                else:
                    st.error(f"Error: {hyp_result.get('_error_message', 'Unknown error')}")
            st.rerun()

    # Display diagnosis result
    diagnosis = st.session_state.get("diagnosis_result")
    if diagnosis:
        if diagnosis.get("_error"):
            st.error(f"⚠️ Diagnosis Error: {diagnosis.get('_error_message', 'Unknown error')}")
        else:
            # Main diagnosis card
            confidence = diagnosis.get("confidence", "Unknown")
            conf_color = {"High": "#6abf4b", "Medium": "#f59e0b", "Low": "#e74c3c"}.get(confidence, "#8b949e")

            st.markdown(f"""
            <div class="metric-card" style="text-align:left; border-left: 4px solid {conf_color};">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <div style="font-size:0.85rem; color:#8b949e; text-transform:uppercase;">Root Cause</div>
                        <div style="font-size:1.1rem; font-weight:600; color:#e6edf3; margin-top:0.3rem;">
                            {diagnosis.get('root_cause', 'N/A')}
                        </div>
                    </div>
                    <div style="text-align:right;">
                        <span class="badge-{'pass' if confidence == 'High' else 'warning' if confidence == 'Medium' else 'fail'}">
                            {confidence} Confidence
                        </span>
                    </div>
                </div>
                <div style="margin-top:0.8rem; display:flex; gap:1rem;">
                    <span class="badge-info">{diagnosis.get('osi_layer', 'N/A')}</span>
                    <span class="badge-info">Severity: {diagnosis.get('severity', 'N/A')}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("")

            # Evidence
            evidence = diagnosis.get("evidence", [])
            if evidence:
                with st.expander("📋 Supporting Evidence", expanded=True):
                    for i, ev in enumerate(evidence, 1):
                        st.markdown(f"**{i}.** {ev}")

            # Supporting Hypotheses
            sup_hyps = diagnosis.get("supporting_hypotheses", [])
            if sup_hyps:
                with st.expander(f"🎯 Supporting Hypotheses ({len(sup_hyps)})", expanded=False):
                    for h in sup_hyps:
                        likelihood = h.get("likelihood", "Medium")
                        badge = "pass" if likelihood == "High" else "warning" if likelihood == "Medium" else "fail"
                        st.markdown(f"""
                        <div class="hypothesis-card active">
                            <div style="display:flex; justify-content:space-between;">
                                <strong>{h.get('hypothesis', 'N/A')}</strong>
                                <span class="badge-{badge}">{likelihood}</span>
                            </div>
                            <div style="margin-top:0.5rem;">
                                <span style="color:#6abf4b;">✓ Supporting:</span> {', '.join(h.get('supporting_evidence', ['None'])) or 'None'}
                            </div>
                            <div>
                                <span style="color:#e74c3c;">✗ Contradicting:</span> {', '.join(h.get('contradicting_evidence', ['None'])) or 'None'}
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

            # Counter Hypotheses
            counter_hyps = diagnosis.get("counter_hypotheses", [])
            if counter_hyps:
                with st.expander(f"🚫 Rejected Hypotheses ({len(counter_hyps)})", expanded=False):
                    for ch in counter_hyps:
                        st.markdown(f"""
                        <div class="hypothesis-card rejected">
                            <strong>{ch.get('hypothesis', 'N/A')}</strong>
                            <div style="margin-top:0.3rem; color:#e74c3c;">
                                Rejected: {ch.get('reason_rejected', 'N/A')}
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

            # Fix Steps
            fix_steps = diagnosis.get("fix_steps", [])
            if fix_steps:
                with st.expander("🔧 Recommended Fix", expanded=True):
                    for step in fix_steps:
                        st.markdown(f'<div class="fix-step">{step}</div>', unsafe_allow_html=True)

            # Verification Steps
            ver_steps = diagnosis.get("verification_steps", [])
            if ver_steps:
                with st.expander("✅ Verification Steps"):
                    for step in ver_steps:
                        st.markdown(f"- `{step}`")

            # ---- Step 3.5: Adaptive Diagnostic Path (if evidence insufficient) ----
            if diagnosis.get("insufficient_evidence") or diagnosis.get("confidence") == "Low":
                st.markdown("### 🔄 Step 3.5: Additional Evidence Needed")
                st.warning("⚠️ The AI reports that evidence is insufficient for a confident diagnosis.")

                next_cmd = diagnosis.get("next_command")
                if next_cmd:
                    st.info(f"**Recommended next command:** `{next_cmd}`")

                new_evidence = st.text_area(
                    "Paste the output of the recommended command:",
                    height=150,
                    key="new_evidence_input",
                    placeholder="Paste the show command output here..."
                )

                if st.button("🔄 Update Diagnosis with New Evidence", key="update_diag_btn"):
                    if new_evidence.strip():
                        st.session_state["additional_evidence"] += f"\n{new_evidence}"
                        with st.spinner("🧠 Updating diagnosis with new evidence..."):
                            updated = diagnose(case, st.session_state["additional_evidence"])
                            st.session_state["diagnosis_result"] = updated

                            # Update diagnostic path
                            diag_path = st.session_state.get("diagnostic_path")
                            if diag_path:
                                diag_path.add_evidence(next_cmd or "user_input", new_evidence)
                                diag_path.update_diagnosis(updated)
                        st.rerun()
                    else:
                        st.warning("Please paste the command output first.")

    # ---- Step 4: Human Review ----
    if diagnosis and not diagnosis.get("_error") and not st.session_state.get("human_review_done"):
        st.markdown("### 👤 Step 4: Human Review")
        st.markdown("Review the AI diagnosis and evidence. **You are the final decision-maker.**")

        col_a, col_e, col_r = st.columns(3)

        with col_a:
            accept = st.button("✅ Accept", key="accept_btn", use_container_width=True)
        with col_e:
            edit = st.button("✏️ Edit", key="edit_btn", use_container_width=True)
        with col_r:
            reject = st.button("❌ Reject", key="reject_btn", use_container_width=True)

        reviewer_comment = st.text_area(
            "Reviewer Comment (required for Edit/Reject):",
            key="reviewer_comment",
            placeholder="Explain your decision..."
        )

        corrected_diagnosis = ""
        if edit or reject:
            corrected_diagnosis = st.text_area(
                "Corrected Diagnosis:",
                key="corrected_diag",
                placeholder="Enter the correct root cause..."
            )

        human_action = None
        if accept:
            human_action = "Accept"
        elif edit:
            human_action = "Edit"
        elif reject:
            human_action = "Reject"

        if human_action:
            # Log the result
            result_entry = {
                "case_id": case.get("case_id", "CUSTOM"),
                "category": case.get("category", ""),
                "ai_root_cause": diagnosis.get("root_cause", ""),
                "ai_confidence": diagnosis.get("confidence", ""),
                "ai_osi_layer": diagnosis.get("osi_layer", ""),
                "human_action": human_action,
                "reviewer_comment": reviewer_comment,
                "corrected_diagnosis": corrected_diagnosis if human_action != "Accept" else "",
                "expected_fault": case.get("expected_fault", ""),
                "root_cause_match": (
                    diagnosis.get("root_cause", "").lower().strip() != ""
                    and any(
                        kw in diagnosis.get("root_cause", "").lower()
                        for kw in case.get("expected_fault", "").lower().split()[:3]
                    )
                ) if case.get("expected_fault") else "N/A",
            }
            log_diagnosis_result(result_entry)

            # Log to Responsible AI if edited or rejected
            if human_action in ("Edit", "Reject"):
                rai_entry = {
                    "case_id": case.get("case_id", "CUSTOM"),
                    "ai_diagnosis": diagnosis.get("root_cause", ""),
                    "ai_confidence": diagnosis.get("confidence", ""),
                    "human_action": human_action,
                    "human_reason": reviewer_comment,
                    "human_corrected_diagnosis": corrected_diagnosis,
                }
                log_responsible_ai(rai_entry)

            st.session_state["human_review_done"] = True
            st.success(f"✅ Review recorded: **{human_action}**")

            if human_action == "Accept":
                st.balloons()

            st.rerun()

    # ---- Step 5: Fix & Verification ----
    if st.session_state.get("human_review_done"):
        st.markdown("### 🏁 Step 5: Fix & Verification")
        st.success("✅ Human review complete. Apply the fix in Packet Tracer and verify.")

        if diagnosis:
            fix_steps = diagnosis.get("fix_steps", [])
            if fix_steps:
                st.markdown("**Apply these commands in Packet Tracer:**")
                for step in fix_steps:
                    st.code(step, language="text")

            ver_steps = diagnosis.get("verification_steps", [])
            if ver_steps:
                st.markdown("**Verify with:**")
                for step in ver_steps:
                    st.code(step, language="text")

        # Compare with expected
        if case.get("expected_fault"):
            with st.expander("📋 Ground Truth Comparison"):
                st.markdown(f"**Expected Fault:** {case['expected_fault']}")
                st.markdown(f"**Expected Fix:** {case.get('expected_fix', 'N/A')}")
                st.markdown(f"**Expected OSI Layer:** {case.get('osi_layer', 'N/A')}")

        if st.button("🔄 Start New Diagnosis", key="new_diag_btn"):
            st.session_state["selected_case"] = None
            st.session_state["diagnosis_result"] = None
            st.session_state["rule_check_results"] = None
            st.session_state["human_review_done"] = False
            st.session_state["additional_evidence"] = ""
            st.session_state["hypothesis_engine"] = None
            st.session_state["diagnostic_path"] = None
            st.rerun()


# ---------------------------------------------------------------------------
# Page: DASHBOARD
# ---------------------------------------------------------------------------
def render_dashboard_page():
    st.markdown('<h1 class="main-header">📊 Dashboard</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Analytics, evaluation metrics, and case distribution overview</p>', unsafe_allow_html=True)

    try:
        cases_df = load_cases()
    except Exception:
        st.error("Could not load case dataset.")
        return

    results_df = load_diagnosis_results()
    rai_df = load_responsible_ai_log()

    # Metric Cards
    metrics = compute_dashboard_metrics(cases_df, results_df, rai_df)

    cols = st.columns(5)
    metric_items = [
        ("total_cases", "Total Cases", "#00bceb"),
        ("categories", "Categories", "#6abf4b"),
        ("high_severity", "High Severity", "#e74c3c"),
        ("evaluated_cases", "Evaluated", "#f59e0b"),
        ("responsible_ai_corrections", "AI Corrections", "#a855f7"),
    ]
    for i, (key, label, color) in enumerate(metric_items):
        with cols[i]:
            val = metrics.get(key, 0)
            st.markdown(f"""<div class="metric-card">
                <div class="metric-value" style="color:{color};">{val}</div>
                <div class="metric-label">{label}</div>
            </div>""", unsafe_allow_html=True)

    st.markdown("")

    # Accuracy metrics row
    if metrics.get("evaluated_cases", 0) > 0:
        cols2 = st.columns(4)
        acc_items = [
            ("accuracy", "Root Cause Accuracy", "%"),
            ("avg_evidence_grounding", "Evidence Grounding", "%"),
            ("total_counter_hypotheses", "Counter Hypotheses", ""),
            ("cases_needing_evidence", "Needed More Evidence", ""),
        ]
        for i, (key, label, suffix) in enumerate(acc_items):
            with cols2[i]:
                val = metrics.get(key, 0)
                display = f"{val}{suffix}" if suffix else val
                st.markdown(f"""<div class="metric-card">
                    <div class="metric-value" style="font-size:1.5rem;">{display}</div>
                    <div class="metric-label">{label}</div>
                </div>""", unsafe_allow_html=True)

    st.markdown("")

    # Charts
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(create_cases_by_category_chart(cases_df), use_container_width=True)
    with col_b:
        st.plotly_chart(create_severity_distribution_chart(cases_df), use_container_width=True)

    col_c, col_d = st.columns(2)
    with col_c:
        st.plotly_chart(create_osi_layer_chart(cases_df), use_container_width=True)
    with col_d:
        st.plotly_chart(create_ai_agreement_chart(results_df), use_container_width=True)

    if not results_df.empty:
        col_e, col_f = st.columns(2)
        with col_e:
            st.plotly_chart(create_confidence_distribution_chart(results_df), use_container_width=True)
        with col_f:
            st.plotly_chart(create_rule_checker_chart(results_df), use_container_width=True)

        st.plotly_chart(create_accuracy_by_category_chart(results_df), use_container_width=True)

    st.plotly_chart(create_responsible_ai_chart(rai_df), use_container_width=True)


# ---------------------------------------------------------------------------
# Page: RESPONSIBLE AI LOG
# ---------------------------------------------------------------------------
def render_responsible_ai_page():
    st.markdown('<h1 class="main-header">📋 Responsible AI Log</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Cases where AI diagnosis was corrected by a human reviewer</p>', unsafe_allow_html=True)

    rai_df = load_responsible_ai_log()

    if rai_df.empty:
        st.info("No responsible AI corrections logged yet. Edit or Reject an AI diagnosis to create entries.")
        return

    # Summary
    total = len(rai_df)
    st.markdown(f"""<div class="metric-card" style="text-align:left;">
        <div style="display:flex; justify-content:space-between;">
            <div>
                <div class="metric-value" style="font-size:2rem;">{total}</div>
                <div class="metric-label">Total AI Corrections</div>
            </div>
            <div style="text-align:right;">
                <span class="badge-warning">Human Oversight Active</span>
            </div>
        </div>
    </div>""", unsafe_allow_html=True)

    st.markdown("")

    # Display each correction
    for idx, row in rai_df.iterrows():
        action_badge = "fail" if row.get("human_action") == "Reject" else "warning"
        st.markdown(f"""
        <div class="hypothesis-card rejected" style="margin-bottom:1rem;">
            <div style="display:flex; justify-content:space-between; margin-bottom:0.5rem;">
                <strong>Case: {row.get('case_id', 'N/A')}</strong>
                <span class="badge-{action_badge}">{row.get('human_action', 'N/A')}</span>
            </div>
            <div style="margin:0.3rem 0;">
                <span style="color:#e74c3c;">🤖 AI Said:</span> {row.get('ai_diagnosis', 'N/A')}
            </div>
            <div style="margin:0.3rem 0;">
                <span style="color:#6abf4b;">👤 Human Corrected:</span> {row.get('human_corrected_diagnosis', 'N/A')}
            </div>
            <div style="margin:0.3rem 0;">
                <span style="color:#8b949e;">💬 Reason:</span> {row.get('human_reason', 'N/A')}
            </div>
            <div style="margin-top:0.3rem; color:#8b949e; font-size:0.8rem;">
                AI Confidence: {row.get('ai_confidence', 'N/A')} | {row.get('timestamp', 'N/A')}
            </div>
        </div>
        """, unsafe_allow_html=True)

    # Table view
    with st.expander("📊 Table View"):
        st.dataframe(rai_df, use_container_width=True)


# ---------------------------------------------------------------------------
# Page: EVALUATION
# ---------------------------------------------------------------------------
def render_evaluation_page():
    st.markdown('<h1 class="main-header">🧪 Evaluation Pipeline</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Run AI diagnosis against all cases and measure accuracy</p>', unsafe_allow_html=True)

    configured, msg = is_api_configured()
    if not configured:
        st.error(f"⚠️ {msg}")
        st.info("Configure your Gemini API key in the .env file to run evaluation.")
        return

    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown("""
        The evaluation pipeline will:
        1. Run AI diagnosis on all 30 cases
        2. Compare AI root cause with the expected ground-truth fault
        3. Check OSI layer accuracy
        4. Measure evidence grounding (does the AI cite real evidence?)
        5. Count counter-hypotheses generated
        6. Run the rule checker on each case
        """)
    with col2:
        st.warning("⚠️ This will make ~30 API calls to Gemini and may take a few minutes.")

    if st.button("🚀 Run Full Evaluation", type="primary", key="run_eval_btn"):
        progress_bar = st.progress(0)
        status_text = st.empty()

        def progress_callback(current, total, case_id):
            progress_bar.progress(current / total)
            status_text.text(f"Evaluating {case_id} ({current}/{total})...")

        with st.spinner("Running evaluation..."):
            results_df = run_full_evaluation(progress_callback=progress_callback)

        progress_bar.progress(1.0)
        status_text.text("✅ Evaluation complete!")

        metrics = compute_metrics(results_df)

        # Display metrics
        st.markdown("### 📊 Results")

        cols = st.columns(4)
        with cols[0]:
            acc = metrics.get("root_cause_accuracy", 0)
            st.markdown(f"""<div class="metric-card">
                <div class="metric-value">{acc:.1f}%</div>
                <div class="metric-label">Root Cause Accuracy</div>
            </div>""", unsafe_allow_html=True)
        with cols[1]:
            layer = metrics.get("layer_accuracy", 0)
            st.markdown(f"""<div class="metric-card">
                <div class="metric-value">{layer:.1f}%</div>
                <div class="metric-label">Layer Accuracy</div>
            </div>""", unsafe_allow_html=True)
        with cols[2]:
            eg = metrics.get("avg_evidence_grounding", 0)
            st.markdown(f"""<div class="metric-card">
                <div class="metric-value">{eg:.1f}%</div>
                <div class="metric-label">Evidence Grounding</div>
            </div>""", unsafe_allow_html=True)
        with cols[3]:
            ch = metrics.get("avg_counter_hypotheses", 0)
            st.markdown(f"""<div class="metric-card">
                <div class="metric-value">{ch:.1f}</div>
                <div class="metric-label">Avg Counter Hypotheses</div>
            </div>""", unsafe_allow_html=True)

        st.markdown("")

        # Accuracy by category
        if "accuracy_by_category" in metrics:
            st.markdown("### Accuracy by Category")
            cat_data = metrics["accuracy_by_category"]
            cat_df = pd.DataFrame(list(cat_data.items()), columns=["Category", "Accuracy (%)"])
            st.dataframe(cat_df, use_container_width=True)

        # Full results table
        st.markdown("### Detailed Results")
        st.dataframe(results_df, use_container_width=True)

        st.success(f"✅ Results saved to `outputs/diagnosis_results.csv`")

    # Show previous results if they exist
    existing = load_diagnosis_results()
    if not existing.empty:
        st.markdown("---")
        st.markdown("### 📂 Previous Evaluation Results")
        metrics = compute_metrics(existing)
        st.json(metrics)
        st.dataframe(existing, use_container_width=True)


# ---------------------------------------------------------------------------
# Page Router
# ---------------------------------------------------------------------------
page = st.session_state.get("current_page", "diagnose")

if page == "diagnose":
    render_diagnose_page()
elif page == "dashboard":
    render_dashboard_page()
elif page == "responsible_ai":
    render_responsible_ai_page()
elif page == "evaluation":
    render_evaluation_page()
