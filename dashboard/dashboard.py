"""
NetSage AI — Dashboard
Interactive Plotly-based dashboard showing evaluation metrics,
case distribution, AI vs Human agreement, and Responsible AI stats.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from utils import load_cases, load_diagnosis_results, load_responsible_ai_log


# ---------------------------------------------------------------------------
# Color Palette (Cisco-inspired)
# ---------------------------------------------------------------------------
COLORS = {
    "primary": "#00bceb",
    "secondary": "#6abf4b",
    "accent": "#ff6b35",
    "warning": "#ffcc00",
    "danger": "#e74c3c",
    "dark": "#0d1117",
    "surface": "#161b22",
    "text": "#e6edf3",
    "muted": "#8b949e",
}

CATEGORY_COLORS = {
    "VLAN": "#00bceb",
    "Gateway": "#6abf4b",
    "DHCP": "#ff6b35",
    "DNS": "#a855f7",
    "Routing": "#f59e0b",
    "ACL": "#ec4899",
    "NAT": "#14b8a6",
    "Wireless": "#8b5cf6",
}

SEVERITY_COLORS = {
    "High": "#e74c3c",
    "Medium": "#f59e0b",
    "Low": "#6abf4b",
}


# ---------------------------------------------------------------------------
# Chart generators
# ---------------------------------------------------------------------------

def create_cases_by_category_chart(cases_df: pd.DataFrame) -> go.Figure:
    """Bar chart of cases by issue category."""
    counts = cases_df["category"].value_counts().reset_index()
    counts.columns = ["Category", "Count"]

    colors = [CATEGORY_COLORS.get(cat, COLORS["primary"]) for cat in counts["Category"]]

    fig = go.Figure(go.Bar(
        x=counts["Category"],
        y=counts["Count"],
        marker_color=colors,
        text=counts["Count"],
        textposition="auto",
    ))
    fig.update_layout(
        title="Cases by Issue Category",
        xaxis_title="Category",
        yaxis_title="Number of Cases",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig


def create_severity_distribution_chart(cases_df: pd.DataFrame) -> go.Figure:
    """Pie chart of severity distribution."""
    counts = cases_df["severity"].value_counts().reset_index()
    counts.columns = ["Severity", "Count"]

    colors = [SEVERITY_COLORS.get(sev, COLORS["muted"]) for sev in counts["Severity"]]

    fig = go.Figure(go.Pie(
        labels=counts["Severity"],
        values=counts["Count"],
        marker=dict(colors=colors),
        hole=0.4,
        textinfo="label+value+percent",
        textfont=dict(color="white"),
    ))
    fig.update_layout(
        title="Severity Distribution",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=20, r=20, t=50, b=20),
        showlegend=True,
    )
    return fig


def create_osi_layer_chart(cases_df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of cases by OSI layer."""
    counts = cases_df["osi_layer"].value_counts().reset_index()
    counts.columns = ["OSI Layer", "Count"]

    fig = go.Figure(go.Bar(
        y=counts["OSI Layer"],
        x=counts["Count"],
        orientation="h",
        marker_color=COLORS["primary"],
        text=counts["Count"],
        textposition="auto",
    ))
    fig.update_layout(
        title="Cases by OSI Layer",
        xaxis_title="Number of Cases",
        yaxis_title="OSI Layer",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=100, r=20, t=50, b=40),
    )
    return fig


def create_ai_agreement_chart(results_df: pd.DataFrame) -> go.Figure:
    """Chart showing AI vs human agreement (accepted/edited/rejected)."""
    if "human_action" not in results_df.columns:
        # Create from root_cause_match if no human review data
        if "root_cause_match" in results_df.columns:
            match_count = results_df["root_cause_match"].sum()
            no_match = len(results_df) - match_count
            labels = ["AI Correct", "AI Incorrect"]
            values = [int(match_count), int(no_match)]
            colors = [COLORS["secondary"], COLORS["danger"]]
        else:
            return _empty_chart("AI Agreement — No data available")
    else:
        counts = results_df["human_action"].value_counts()
        labels = counts.index.tolist()
        values = counts.values.tolist()
        color_map = {
            "Accept": COLORS["secondary"],
            "Edit": COLORS["warning"],
            "Reject": COLORS["danger"]
        }
        colors = [color_map.get(l, COLORS["muted"]) for l in labels]

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        marker=dict(colors=colors),
        hole=0.45,
        textinfo="label+value+percent",
        textfont=dict(color="white"),
    ))
    fig.update_layout(
        title="AI vs Human Agreement",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=20, r=20, t=50, b=20),
    )
    return fig


def create_confidence_distribution_chart(results_df: pd.DataFrame) -> go.Figure:
    """Bar chart of AI confidence levels."""
    if "ai_confidence" not in results_df.columns:
        return _empty_chart("Confidence Distribution — No data available")

    counts = results_df["ai_confidence"].value_counts().reset_index()
    counts.columns = ["Confidence", "Count"]

    color_map = {
        "High": COLORS["secondary"],
        "Medium": COLORS["warning"],
        "Low": COLORS["danger"]
    }
    colors = [color_map.get(c, COLORS["muted"]) for c in counts["Confidence"]]

    fig = go.Figure(go.Bar(
        x=counts["Confidence"],
        y=counts["Count"],
        marker_color=colors,
        text=counts["Count"],
        textposition="auto",
    ))
    fig.update_layout(
        title="AI Confidence Distribution",
        xaxis_title="Confidence Level",
        yaxis_title="Cases",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig


def create_rule_checker_chart(results_df: pd.DataFrame) -> go.Figure:
    """Chart showing rule checker confirmations vs disagreements."""
    if "rule_checker_failures" not in results_df.columns:
        return _empty_chart("Rule Checker — No data available")

    has_failures = (results_df["rule_checker_failures"] > 0).sum()
    no_failures = len(results_df) - has_failures

    fig = go.Figure(go.Bar(
        x=["Checks Passed", "Issues Detected"],
        y=[int(no_failures), int(has_failures)],
        marker_color=[COLORS["secondary"], COLORS["accent"]],
        text=[int(no_failures), int(has_failures)],
        textposition="auto",
    ))
    fig.update_layout(
        title="Rule Checker Results",
        yaxis_title="Cases",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig


def create_accuracy_by_category_chart(results_df: pd.DataFrame) -> go.Figure:
    """Bar chart of root cause accuracy by category."""
    if "root_cause_match" not in results_df.columns or "category" not in results_df.columns:
        return _empty_chart("Accuracy by Category — No data available")

    accuracy = (
        results_df.groupby("category")["root_cause_match"]
        .mean() * 100
    ).reset_index()
    accuracy.columns = ["Category", "Accuracy (%)"]

    colors = [CATEGORY_COLORS.get(cat, COLORS["primary"]) for cat in accuracy["Category"]]

    fig = go.Figure(go.Bar(
        x=accuracy["Category"],
        y=accuracy["Accuracy (%)"],
        marker_color=colors,
        text=[f"{v:.0f}%" for v in accuracy["Accuracy (%)"]],
        textposition="auto",
    ))
    fig.update_layout(
        title="Root Cause Accuracy by Category",
        xaxis_title="Category",
        yaxis_title="Accuracy (%)",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=40, r=20, t=50, b=40),
        yaxis=dict(range=[0, 100]),
    )
    return fig


def create_responsible_ai_chart(rai_df: pd.DataFrame) -> go.Figure:
    """Chart showing responsible AI corrections."""
    if rai_df.empty:
        return _empty_chart("Responsible AI — No corrections logged yet")

    if "human_action" in rai_df.columns:
        counts = rai_df["human_action"].value_counts().reset_index()
        counts.columns = ["Action", "Count"]
    else:
        counts = pd.DataFrame({"Action": ["Corrections"], "Count": [len(rai_df)]})

    fig = go.Figure(go.Bar(
        x=counts["Action"],
        y=counts["Count"],
        marker_color=[COLORS["warning"], COLORS["danger"]][:len(counts)],
        text=counts["Count"],
        textposition="auto",
    ))
    fig.update_layout(
        title=f"Responsible AI Log ({len(rai_df)} corrections)",
        xaxis_title="Human Action",
        yaxis_title="Cases",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig


def _empty_chart(title: str) -> go.Figure:
    """Create an empty placeholder chart."""
    fig = go.Figure()
    fig.update_layout(
        title=title,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text"]),
        annotations=[dict(
            text="No data available yet.<br>Run diagnosis or evaluation first.",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color=COLORS["muted"])
        )]
    )
    return fig


# ---------------------------------------------------------------------------
# Metric cards
# ---------------------------------------------------------------------------

def compute_dashboard_metrics(
    cases_df: pd.DataFrame,
    results_df: pd.DataFrame,
    rai_df: pd.DataFrame
) -> dict:
    """Compute all metrics for the dashboard summary cards."""
    metrics = {
        "total_cases": len(cases_df),
        "categories": cases_df["category"].nunique() if "category" in cases_df.columns else 0,
        "high_severity": (
            (cases_df["severity"] == "High").sum()
            if "severity" in cases_df.columns else 0
        ),
    }

    if not results_df.empty:
        metrics["evaluated_cases"] = len(results_df)
        if "root_cause_match" in results_df.columns:
            metrics["accuracy"] = round(
                results_df["root_cause_match"].mean() * 100, 1
            )
        if "evidence_grounding_score" in results_df.columns:
            metrics["avg_evidence_grounding"] = round(
                results_df["evidence_grounding_score"].mean() * 100, 1
            )
        if "counter_hypotheses_count" in results_df.columns:
            metrics["total_counter_hypotheses"] = int(
                results_df["counter_hypotheses_count"].sum()
            )
        if "insufficient_evidence_flagged" in results_df.columns:
            metrics["cases_needing_evidence"] = int(
                results_df["insufficient_evidence_flagged"].sum()
            )
    else:
        metrics["evaluated_cases"] = 0
        metrics["accuracy"] = 0
        metrics["avg_evidence_grounding"] = 0

    metrics["responsible_ai_corrections"] = len(rai_df)

    return metrics
