"""
NetSage AI — Hypothesis Engine
Counter-hypothesis testing: generate, track, and evaluate competing fault hypotheses.
"""

import json
from typing import Any


class HypothesisEngine:
    """Manages competing fault hypotheses for a troubleshooting case.
    
    Tracks supporting evidence, contradicting evidence, and unresolved
    questions for each hypothesis. Implements counter-hypothesis testing
    to avoid premature diagnosis.
    """

    def __init__(self):
        self.hypotheses: list[dict] = []
        self.evidence_log: list[str] = []
        self.iteration: int = 0

    def load_from_ai_response(self, ai_response: dict):
        """Load hypotheses from an AI diagnosis or hypothesis response."""
        # Load from supporting_hypotheses
        if "supporting_hypotheses" in ai_response:
            for h in ai_response["supporting_hypotheses"]:
                self.add_hypothesis(
                    description=h.get("hypothesis", ""),
                    category=h.get("category", "Unknown"),
                    supporting_evidence=h.get("supporting_evidence", []),
                    contradicting_evidence=h.get("contradicting_evidence", []),
                    likelihood=h.get("likelihood", "Medium")
                )

        # Load from hypotheses list (hypothesis prompt format)
        if "hypotheses" in ai_response:
            for h in ai_response["hypotheses"]:
                self.add_hypothesis(
                    description=h.get("hypothesis", ""),
                    category=h.get("category", "Unknown"),
                    osi_layer=h.get("osi_layer", "Unknown"),
                    supporting_evidence=h.get("supporting_evidence", []),
                    contradicting_evidence=h.get("contradicting_evidence", []),
                    unresolved_questions=h.get("unresolved_questions", []),
                    likelihood=h.get("likelihood", "Medium"),
                    recommended_command=h.get("recommended_command", None)
                )

        # Load counter-hypotheses as rejected
        if "counter_hypotheses" in ai_response:
            for ch in ai_response["counter_hypotheses"]:
                self.add_hypothesis(
                    description=ch.get("hypothesis", ""),
                    category="Counter",
                    contradicting_evidence=ch.get("contradicting_evidence", []),
                    likelihood="Low",
                    rejected=True,
                    rejection_reason=ch.get("reason_rejected", "")
                )

    def add_hypothesis(
        self,
        description: str,
        category: str = "Unknown",
        osi_layer: str = "Unknown",
        supporting_evidence: list[str] | None = None,
        contradicting_evidence: list[str] | None = None,
        unresolved_questions: list[str] | None = None,
        likelihood: str = "Medium",
        recommended_command: str | None = None,
        rejected: bool = False,
        rejection_reason: str = ""
    ):
        """Add a new hypothesis to the engine."""
        hypothesis = {
            "id": len(self.hypotheses) + 1,
            "description": description,
            "category": category,
            "osi_layer": osi_layer,
            "supporting_evidence": supporting_evidence or [],
            "contradicting_evidence": contradicting_evidence or [],
            "unresolved_questions": unresolved_questions or [],
            "likelihood": likelihood,
            "recommended_command": recommended_command,
            "rejected": rejected,
            "rejection_reason": rejection_reason,
            "iteration_added": self.iteration
        }
        self.hypotheses.append(hypothesis)
        return hypothesis

    def update_with_new_evidence(self, evidence: str, ai_update: dict | None = None):
        """Update hypotheses when new evidence arrives."""
        self.iteration += 1
        self.evidence_log.append(evidence)

        if ai_update:
            # Update existing hypotheses based on AI re-evaluation
            if "hypotheses" in ai_update:
                for ai_h in ai_update["hypotheses"]:
                    matching = self._find_matching_hypothesis(ai_h.get("hypothesis", ""))
                    if matching:
                        matching["supporting_evidence"].extend(
                            ai_h.get("supporting_evidence", [])
                        )
                        matching["contradicting_evidence"].extend(
                            ai_h.get("contradicting_evidence", [])
                        )
                        matching["likelihood"] = ai_h.get("likelihood", matching["likelihood"])
                        if ai_h.get("unresolved_questions"):
                            matching["unresolved_questions"] = ai_h["unresolved_questions"]
                    else:
                        # New hypothesis from updated analysis
                        self.add_hypothesis(
                            description=ai_h.get("hypothesis", ""),
                            category=ai_h.get("category", "Unknown"),
                            supporting_evidence=ai_h.get("supporting_evidence", []),
                            contradicting_evidence=ai_h.get("contradicting_evidence", []),
                            likelihood=ai_h.get("likelihood", "Medium")
                        )

    def _find_matching_hypothesis(self, description: str) -> dict | None:
        """Find an existing hypothesis that closely matches a description."""
        desc_lower = description.lower()
        for h in self.hypotheses:
            if not h["rejected"]:
                # Simple keyword overlap check
                h_words = set(h["description"].lower().split())
                d_words = set(desc_lower.split())
                overlap = len(h_words & d_words) / max(len(h_words | d_words), 1)
                if overlap > 0.4:
                    return h
        return None

    def get_active_hypotheses(self) -> list[dict]:
        """Return hypotheses that are not rejected."""
        return [h for h in self.hypotheses if not h["rejected"]]

    def get_rejected_hypotheses(self) -> list[dict]:
        """Return rejected/weakened hypotheses."""
        return [h for h in self.hypotheses if h["rejected"]]

    def get_strongest_hypothesis(self) -> dict | None:
        """Return the hypothesis with the highest likelihood."""
        active = self.get_active_hypotheses()
        if not active:
            return None

        priority = {"High": 3, "Medium": 2, "Low": 1}
        return max(active, key=lambda h: priority.get(h["likelihood"], 0))

    def reject_hypothesis(self, hypothesis_id: int, reason: str):
        """Reject a hypothesis with a reason."""
        for h in self.hypotheses:
            if h["id"] == hypothesis_id:
                h["rejected"] = True
                h["rejection_reason"] = reason
                h["likelihood"] = "Low"
                return True
        return False

    def is_evidence_sufficient(self) -> bool:
        """Determine if current evidence is sufficient for a diagnosis.
        
        Evidence is sufficient when:
        - There is exactly one High-likelihood hypothesis, OR
        - There are no unresolved questions on the strongest hypothesis, OR
        - The strongest hypothesis has significantly more supporting evidence
          than contradicting evidence.
        """
        active = self.get_active_hypotheses()
        if not active:
            return False

        high_likelihood = [h for h in active if h["likelihood"] == "High"]

        # Clear winner
        if len(high_likelihood) == 1:
            strongest = high_likelihood[0]
            # Check it has supporting evidence and limited contradicting evidence
            if (len(strongest["supporting_evidence"]) > 0 and
                    len(strongest["contradicting_evidence"]) == 0):
                return True

        # Strongest has no unresolved questions
        strongest = self.get_strongest_hypothesis()
        if strongest and not strongest["unresolved_questions"]:
            if len(strongest["supporting_evidence"]) >= 2:
                return True

        return False

    def get_summary(self) -> dict:
        """Get a summary of the hypothesis engine state."""
        active = self.get_active_hypotheses()
        rejected = self.get_rejected_hypotheses()
        strongest = self.get_strongest_hypothesis()

        return {
            "total_hypotheses": len(self.hypotheses),
            "active_count": len(active),
            "rejected_count": len(rejected),
            "evidence_iterations": self.iteration,
            "evidence_sufficient": self.is_evidence_sufficient(),
            "strongest_hypothesis": strongest["description"] if strongest else None,
            "strongest_likelihood": strongest["likelihood"] if strongest else None,
            "active_hypotheses": [
                {
                    "id": h["id"],
                    "description": h["description"],
                    "category": h["category"],
                    "likelihood": h["likelihood"],
                    "supporting_count": len(h["supporting_evidence"]),
                    "contradicting_count": len(h["contradicting_evidence"]),
                    "unresolved_count": len(h["unresolved_questions"])
                }
                for h in active
            ],
            "rejected_hypotheses": [
                {
                    "id": h["id"],
                    "description": h["description"],
                    "reason": h["rejection_reason"]
                }
                for h in rejected
            ]
        }

    def to_dict(self) -> dict:
        """Serialize the engine state for storage."""
        return {
            "hypotheses": self.hypotheses,
            "evidence_log": self.evidence_log,
            "iteration": self.iteration
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HypothesisEngine":
        """Restore engine state from stored data."""
        engine = cls()
        engine.hypotheses = data.get("hypotheses", [])
        engine.evidence_log = data.get("evidence_log", [])
        engine.iteration = data.get("iteration", 0)
        return engine
