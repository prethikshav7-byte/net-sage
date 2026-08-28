"""
NetSage AI — Evaluation Pipeline
Runs AI diagnosis against all cases and computes evaluation metrics.
"""

import json
import pandas as pd
from datetime import datetime
from pathlib import Path

from utils import load_cases, load_diagnosis_results, OUTPUTS_DIR, LOGS_DIR
from rule_checker import RuleChecker
from ai_diagnosis import diagnose, is_api_configured


def evaluate_single_case(case: dict, checker: RuleChecker) -> dict:
    """Evaluate a single case: run AI diagnosis + rule checker and compare to ground truth.
    
    Returns a result dict with evaluation metrics.
    """
    case_id = case.get("case_id", "")
    expected_fault = case.get("expected_fault", "")
    expected_layer = case.get("osi_layer", "")
    expected_fix = case.get("expected_fix", "")
    category = case.get("category", "")

    # Run AI diagnosis
    ai_result = diagnose(case)

    # Run rule checker
    rule_results = checker.run_all_checks(case)
    rule_failures = [r for r in rule_results if not r["passed"]]

    # Evaluate root cause accuracy (simple keyword matching)
    ai_root_cause = ai_result.get("root_cause", "").lower()
    expected_lower = expected_fault.lower()

    # Check for key phrase overlap
    expected_keywords = set(expected_lower.split())
    ai_keywords = set(ai_root_cause.split())
    keyword_overlap = len(expected_keywords & ai_keywords) / max(len(expected_keywords), 1)

    root_cause_match = keyword_overlap > 0.3  # At least 30% keyword overlap

    # Check OSI layer match
    ai_layer = ai_result.get("osi_layer", "")
    layer_match = ai_layer.lower().strip() == expected_layer.lower().strip()

    # Check evidence grounding
    show_outputs = case.get("show_outputs", "")
    evidence_list = ai_result.get("evidence", [])
    grounded_count = 0
    for ev in evidence_list:
        # Check if the evidence references something actually in the show output
        ev_keywords = [w for w in ev.lower().split() if len(w) > 4]
        if any(kw in show_outputs.lower() for kw in ev_keywords):
            grounded_count += 1
    evidence_grounding = grounded_count / max(len(evidence_list), 1)

    # Check if AI requested more evidence when appropriate
    insufficient = ai_result.get("insufficient_evidence", False)

    return {
        "case_id": case_id,
        "category": category,
        "expected_fault": expected_fault,
        "ai_root_cause": ai_result.get("root_cause", ""),
        "root_cause_match": root_cause_match,
        "expected_osi_layer": expected_layer,
        "ai_osi_layer": ai_layer,
        "layer_match": layer_match,
        "ai_confidence": ai_result.get("confidence", ""),
        "ai_severity": ai_result.get("severity", ""),
        "evidence_count": len(evidence_list),
        "evidence_grounding_score": round(evidence_grounding, 2),
        "rule_checker_failures": len(rule_failures),
        "rule_checker_details": json.dumps(rule_failures),
        "insufficient_evidence_flagged": insufficient,
        "has_fix_steps": len(ai_result.get("fix_steps", [])) > 0,
        "has_next_command": ai_result.get("next_command") is not None,
        "counter_hypotheses_count": len(ai_result.get("counter_hypotheses", [])),
        "supporting_hypotheses_count": len(ai_result.get("supporting_hypotheses", [])),
        "timestamp": datetime.now().isoformat()
    }


def run_full_evaluation(progress_callback=None) -> pd.DataFrame:
    """Run evaluation across all cases in the dataset.
    
    Args:
        progress_callback: Optional callable(current, total, case_id) for progress updates.
        
    Returns:
        DataFrame with evaluation results for all cases.
    """
    cases_df = load_cases()
    checker = RuleChecker()
    results = []

    total = len(cases_df)
    for idx, (_, case) in enumerate(cases_df.iterrows()):
        case_dict = case.to_dict()

        if progress_callback:
            progress_callback(idx + 1, total, case_dict.get("case_id", ""))

        try:
            result = evaluate_single_case(case_dict, checker)
            results.append(result)
        except Exception as e:
            results.append({
                "case_id": case_dict.get("case_id", f"UNKNOWN-{idx}"),
                "category": case_dict.get("category", ""),
                "expected_fault": case_dict.get("expected_fault", ""),
                "ai_root_cause": f"Error: {str(e)}",
                "root_cause_match": False,
                "timestamp": datetime.now().isoformat()
            })

    results_df = pd.DataFrame(results)

    # Save results
    output_path = OUTPUTS_DIR / "diagnosis_results.csv"
    results_df.to_csv(output_path, index=False)

    return results_df


def compute_metrics(results_df: pd.DataFrame) -> dict:
    """Compute aggregate evaluation metrics from results.
    
    Returns a dict of metric name -> value.
    """
    if results_df.empty:
        return {"error": "No results to evaluate"}

    total = len(results_df)

    metrics = {
        "total_cases": total,
        "root_cause_accuracy": (
            results_df["root_cause_match"].sum() / total * 100
            if "root_cause_match" in results_df.columns else 0
        ),
        "layer_accuracy": (
            results_df["layer_match"].sum() / total * 100
            if "layer_match" in results_df.columns else 0
        ),
        "avg_evidence_grounding": (
            results_df["evidence_grounding_score"].mean() * 100
            if "evidence_grounding_score" in results_df.columns else 0
        ),
        "cases_with_fix_steps": (
            results_df["has_fix_steps"].sum()
            if "has_fix_steps" in results_df.columns else 0
        ),
        "cases_with_next_command": (
            results_df["has_next_command"].sum()
            if "has_next_command" in results_df.columns else 0
        ),
        "insufficient_evidence_flagged": (
            results_df["insufficient_evidence_flagged"].sum()
            if "insufficient_evidence_flagged" in results_df.columns else 0
        ),
        "avg_counter_hypotheses": (
            results_df["counter_hypotheses_count"].mean()
            if "counter_hypotheses_count" in results_df.columns else 0
        ),
        "total_rule_checker_failures": (
            results_df["rule_checker_failures"].sum()
            if "rule_checker_failures" in results_df.columns else 0
        ),
    }

    # Confidence distribution
    if "ai_confidence" in results_df.columns:
        conf_dist = results_df["ai_confidence"].value_counts().to_dict()
        metrics["confidence_distribution"] = conf_dist

    # Category breakdown
    if "category" in results_df.columns and "root_cause_match" in results_df.columns:
        category_accuracy = (
            results_df.groupby("category")["root_cause_match"]
            .mean() * 100
        ).to_dict()
        metrics["accuracy_by_category"] = category_accuracy

    return metrics


if __name__ == "__main__":
    # Run evaluation from command line
    configured, msg = is_api_configured()
    if not configured:
        print(f"❌ {msg}")
        exit(1)

    print("🔍 Running NetSage AI Evaluation Pipeline...")
    print("=" * 60)

    def progress(current, total, case_id):
        print(f"  [{current}/{total}] Evaluating {case_id}...")

    results = run_full_evaluation(progress_callback=progress)
    metrics = compute_metrics(results)

    print("\n" + "=" * 60)
    print("📊 EVALUATION RESULTS")
    print("=" * 60)
    for key, value in metrics.items():
        if isinstance(value, dict):
            print(f"\n  {key}:")
            for k, v in value.items():
                print(f"    {k}: {v:.1f}%" if isinstance(v, float) else f"    {k}: {v}")
        elif isinstance(value, float):
            print(f"  {key}: {value:.1f}%")
        else:
            print(f"  {key}: {value}")

    print(f"\n✅ Results saved to {OUTPUTS_DIR / 'diagnosis_results.csv'}")
