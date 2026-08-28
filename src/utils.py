"""
NetSage AI — Shared Utilities
CSV I/O, JSON validation, evidence parsing, logging helpers.
"""

import os
import re
import json
import csv
import pandas as pd
from datetime import datetime
from pathlib import Path


# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PROMPTS_DIR = PROJECT_ROOT / "prompts"
LOGS_DIR = PROJECT_ROOT / "logs"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

# Ensure output directories exist
LOGS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Dataset helpers
# ---------------------------------------------------------------------------

def load_cases(path: str | None = None) -> pd.DataFrame:
    """Load the troubleshooting case dataset."""
    if path is None:
        path = DATA_DIR / "cases.csv"
    return pd.read_csv(path, encoding="utf-8")


def get_case_by_id(case_id: str, df: pd.DataFrame | None = None) -> dict | None:
    """Return a single case as a dict, or None if not found."""
    if df is None:
        df = load_cases()
    match = df[df["case_id"] == case_id]
    if match.empty:
        return None
    return match.iloc[0].to_dict()


# ---------------------------------------------------------------------------
# Prompt helpers
# ---------------------------------------------------------------------------

def load_prompt(name: str) -> str:
    """Load a prompt template from the prompts/ directory."""
    path = PROMPTS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8")


def fill_prompt(template: str, **kwargs) -> str:
    """Fill placeholders in a prompt template.
    
    Placeholders look like {symptom}, {topology}, etc.
    """
    for key, value in kwargs.items():
        placeholder = "{" + key + "}"
        template = template.replace(placeholder, str(value) if value else "N/A")
    return template


# ---------------------------------------------------------------------------
# JSON validation
# ---------------------------------------------------------------------------

REQUIRED_DIAGNOSIS_FIELDS = [
    "root_cause", "confidence", "osi_layer", "severity",
    "evidence", "fix_steps", "insufficient_evidence"
]

VALID_CONFIDENCE = {"High", "Medium", "Low"}
VALID_OSI_LAYERS = {
    "Layer 1", "Layer 2", "Layer 3", "Layer 4", "Layer 7", "Unknown"
}
VALID_SEVERITY = {"High", "Medium", "Low"}


def validate_diagnosis_json(data: dict) -> tuple[bool, list[str]]:
    """Validate an AI diagnosis JSON response.
    
    Returns (is_valid, list_of_errors).
    """
    errors = []

    # Check required fields
    for field in REQUIRED_DIAGNOSIS_FIELDS:
        if field not in data:
            errors.append(f"Missing required field: {field}")

    # Validate confidence
    if "confidence" in data and data["confidence"] not in VALID_CONFIDENCE:
        errors.append(
            f"Invalid confidence '{data['confidence']}'. Must be one of {VALID_CONFIDENCE}"
        )

    # Validate OSI layer
    if "osi_layer" in data and data["osi_layer"] not in VALID_OSI_LAYERS:
        errors.append(
            f"Invalid osi_layer '{data['osi_layer']}'. Must be one of {VALID_OSI_LAYERS}"
        )

    # Validate severity
    if "severity" in data and data["severity"] not in VALID_SEVERITY:
        errors.append(
            f"Invalid severity '{data['severity']}'. Must be one of {VALID_SEVERITY}"
        )

    # Validate evidence is a list
    if "evidence" in data and not isinstance(data["evidence"], list):
        errors.append("'evidence' must be a list")

    # Validate fix_steps is a list
    if "fix_steps" in data and not isinstance(data["fix_steps"], list):
        errors.append("'fix_steps' must be a list")

    # Validate insufficient_evidence is boolean
    if "insufficient_evidence" in data and not isinstance(data["insufficient_evidence"], bool):
        errors.append("'insufficient_evidence' must be a boolean")

    return (len(errors) == 0, errors)


def parse_json_response(text: str) -> dict | None:
    """Extract and parse JSON from an LLM response.
    
    Handles cases where the model wraps JSON in markdown code fences.
    """
    # Try direct parse first
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from code fences
    patterns = [
        r"```json\s*(.*?)\s*```",
        r"```\s*(.*?)\s*```",
        r"\{.*\}"
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1) if "```" in pattern else match.group(0))
            except (json.JSONDecodeError, IndexError):
                continue

    return None


# ---------------------------------------------------------------------------
# Evidence parsing
# ---------------------------------------------------------------------------

def extract_ip_addresses(text: str) -> list[str]:
    """Extract all IPv4 addresses from text."""
    pattern = r"\b(?:\d{1,3}\.){3}\d{1,3}\b"
    return re.findall(pattern, text)


def extract_interfaces(text: str) -> list[str]:
    """Extract Cisco interface names from text."""
    pattern = r"(?:GigabitEthernet|FastEthernet|Serial|Loopback|Vlan|Tunnel)\d+(?:/\d+)*(?:\.\d+)?"
    return re.findall(pattern, text, re.IGNORECASE)


def extract_vlans(text: str) -> list[int]:
    """Extract VLAN IDs mentioned in text."""
    # Match "VLAN XX" or "vlan XX" patterns
    pattern = r"(?:vlan|VLAN)\s+(\d+)"
    matches = re.findall(pattern, text)
    vlans = []
    for m in matches:
        try:
            vid = int(m)
            if 1 <= vid <= 4094:
                vlans.append(vid)
        except ValueError:
            pass
    return list(set(vlans))


def check_interface_status(show_output: str) -> list[dict]:
    """Parse show ip interface brief output for down interfaces."""
    down_interfaces = []
    lines = show_output.strip().split("\n")
    for line in lines:
        if re.search(r"(administratively down|down\s+down)", line, re.IGNORECASE):
            parts = line.split()
            if parts:
                down_interfaces.append({
                    "interface": parts[0],
                    "status": "down",
                    "detail": line.strip()
                })
    return down_interfaces


# ---------------------------------------------------------------------------
# Logging helpers
# ---------------------------------------------------------------------------

def log_diagnosis_result(result: dict, filepath: str | None = None):
    """Append a diagnosis result to the results CSV."""
    if filepath is None:
        filepath = OUTPUTS_DIR / "diagnosis_results.csv"

    result["timestamp"] = datetime.now().isoformat()

    file_exists = Path(filepath).exists()
    with open(filepath, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=result.keys())
        if not file_exists:
            writer.writeheader()
        writer.writerow(result)


def log_responsible_ai(entry: dict, filepath: str | None = None):
    """Append a responsible AI correction entry."""
    if filepath is None:
        filepath = LOGS_DIR / "responsible_ai_log.csv"

    entry["timestamp"] = datetime.now().isoformat()

    file_exists = Path(filepath).exists()
    with open(filepath, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=entry.keys())
        if not file_exists:
            writer.writeheader()
        writer.writerow(entry)


def load_responsible_ai_log(filepath: str | None = None) -> pd.DataFrame:
    """Load the responsible AI log."""
    if filepath is None:
        filepath = LOGS_DIR / "responsible_ai_log.csv"
    if not Path(filepath).exists():
        return pd.DataFrame()
    return pd.read_csv(filepath, encoding="utf-8")


def load_diagnosis_results(filepath: str | None = None) -> pd.DataFrame:
    """Load stored diagnosis results."""
    if filepath is None:
        filepath = OUTPUTS_DIR / "diagnosis_results.csv"
    if not Path(filepath).exists():
        return pd.DataFrame()
    return pd.read_csv(filepath, encoding="utf-8")
