"""
NetSage AI — Adaptive Diagnostic Path
Evidence-driven diagnostic workflow that recommends next commands
when evidence is insufficient for a confident diagnosis.
"""

import json
from typing import Any

from hypothesis_engine import HypothesisEngine


class DiagnosticPath:
    """Manages the evidence-driven adaptive diagnostic workflow.
    
    Instead of immediately guessing the root cause, this module:
    1. Evaluates whether current evidence is sufficient
    2. If insufficient, recommends the next diagnostic command
    3. Accepts new evidence and updates the diagnosis
    4. Tracks the complete diagnostic path (commands run, evidence gathered)
    5. Stops only when sufficient evidence supports a final diagnosis
    """

    def __init__(self, case: dict):
        self.case = case
        self.hypothesis_engine = HypothesisEngine()
        self.diagnostic_steps: list[dict] = []
        self.commands_run: list[str] = []
        self.all_evidence: str = case.get("show_outputs", "")
        self.current_diagnosis: dict | None = None
        self.is_complete: bool = False
        self.max_iterations: int = 5  # Safety limit

    def initialize(self, ai_diagnosis: dict, ai_hypotheses: dict | None = None):
        """Initialize the diagnostic path with the first AI analysis.
        
        Args:
            ai_diagnosis: Initial AI diagnosis response
            ai_hypotheses: Initial hypothesis generation response (optional)
        """
        self.current_diagnosis = ai_diagnosis
        self.hypothesis_engine.load_from_ai_response(ai_diagnosis)

        if ai_hypotheses:
            self.hypothesis_engine.load_from_ai_response(ai_hypotheses)

        # Record the initial step
        self.diagnostic_steps.append({
            "step": 1,
            "type": "initial_analysis",
            "diagnosis": ai_diagnosis,
            "evidence_sufficient": self.hypothesis_engine.is_evidence_sufficient(),
            "strongest_hypothesis": (
                self.hypothesis_engine.get_strongest_hypothesis() or {}
            ).get("description", "None")
        })

        # Check if we already have enough evidence
        if (ai_diagnosis.get("confidence") == "High" and
                not ai_diagnosis.get("insufficient_evidence", False)):
            self.is_complete = True

    def needs_more_evidence(self) -> bool:
        """Check if the diagnostic path needs more evidence."""
        if self.is_complete:
            return False

        if self.current_diagnosis is None:
            return True

        # Check AI's own assessment
        if self.current_diagnosis.get("insufficient_evidence", False):
            return True

        # Check hypothesis engine
        if not self.hypothesis_engine.is_evidence_sufficient():
            return True

        # Low confidence means more evidence needed
        if self.current_diagnosis.get("confidence") == "Low":
            return True

        return False

    def get_recommended_command(self) -> dict:
        """Get the next recommended diagnostic command.
        
        Returns a dict with command info, or uses the AI's recommendation.
        """
        if self.current_diagnosis and self.current_diagnosis.get("next_command"):
            return {
                "command": self.current_diagnosis["next_command"],
                "source": "ai_diagnosis",
                "purpose": "Gather additional evidence for diagnosis"
            }

        # Check hypothesis recommendations
        strongest = self.hypothesis_engine.get_strongest_hypothesis()
        if strongest and strongest.get("recommended_command"):
            return {
                "command": strongest["recommended_command"],
                "source": "hypothesis_engine",
                "purpose": f"Investigate hypothesis: {strongest['description']}"
            }

        return {
            "command": "show running-config",
            "source": "fallback",
            "purpose": "Gather comprehensive configuration data"
        }

    def add_evidence(self, command: str, output: str):
        """Add new evidence from a diagnostic command.
        
        Args:
            command: The command that was run
            output: The command's output
        """
        self.commands_run.append(command)
        new_evidence = f"\n{command}:\n{output}"
        self.all_evidence += new_evidence
        self.hypothesis_engine.update_with_new_evidence(new_evidence)

    def update_diagnosis(self, new_diagnosis: dict, new_hypotheses: dict | None = None):
        """Update the diagnostic path with a new AI analysis.
        
        Args:
            new_diagnosis: Updated AI diagnosis after new evidence
            new_hypotheses: Updated hypotheses (optional)
        """
        self.current_diagnosis = new_diagnosis

        if new_hypotheses:
            self.hypothesis_engine.update_with_new_evidence("", new_hypotheses)

        step_num = len(self.diagnostic_steps) + 1
        self.diagnostic_steps.append({
            "step": step_num,
            "type": "evidence_update",
            "command_run": self.commands_run[-1] if self.commands_run else None,
            "diagnosis": new_diagnosis,
            "evidence_sufficient": self.hypothesis_engine.is_evidence_sufficient(),
            "strongest_hypothesis": (
                self.hypothesis_engine.get_strongest_hypothesis() or {}
            ).get("description", "None")
        })

        # Check completion
        if (new_diagnosis.get("confidence") in ("High", "Medium") and
                not new_diagnosis.get("insufficient_evidence", False)):
            self.is_complete = True
        elif step_num >= self.max_iterations:
            self.is_complete = True  # Safety limit reached

    def get_diagnostic_path_summary(self) -> dict:
        """Get a summary of the entire diagnostic path."""
        return {
            "total_steps": len(self.diagnostic_steps),
            "commands_run": self.commands_run,
            "is_complete": self.is_complete,
            "final_diagnosis": self.current_diagnosis,
            "hypothesis_summary": self.hypothesis_engine.get_summary(),
            "steps": self.diagnostic_steps
        }

    def get_evidence_timeline(self) -> list[dict]:
        """Get a timeline of evidence gathering for display."""
        timeline = []
        for step in self.diagnostic_steps:
            entry = {
                "step": step["step"],
                "type": step["type"],
                "evidence_sufficient": step["evidence_sufficient"],
                "strongest_hypothesis": step["strongest_hypothesis"]
            }
            if step.get("command_run"):
                entry["command"] = step["command_run"]
            if step.get("diagnosis", {}).get("confidence"):
                entry["confidence"] = step["diagnosis"]["confidence"]
            timeline.append(entry)
        return timeline

    def to_dict(self) -> dict:
        """Serialize the diagnostic path state."""
        return {
            "case_id": self.case.get("case_id", ""),
            "diagnostic_steps": self.diagnostic_steps,
            "commands_run": self.commands_run,
            "all_evidence": self.all_evidence,
            "current_diagnosis": self.current_diagnosis,
            "is_complete": self.is_complete,
            "hypothesis_engine": self.hypothesis_engine.to_dict()
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DiagnosticPath":
        """Restore diagnostic path from stored data."""
        path = cls({"case_id": data.get("case_id", ""), "show_outputs": data.get("all_evidence", "")})
        path.diagnostic_steps = data.get("diagnostic_steps", [])
        path.commands_run = data.get("commands_run", [])
        path.all_evidence = data.get("all_evidence", "")
        path.current_diagnosis = data.get("current_diagnosis")
        path.is_complete = data.get("is_complete", False)
        path.hypothesis_engine = HypothesisEngine.from_dict(
            data.get("hypothesis_engine", {})
        )
        return path
