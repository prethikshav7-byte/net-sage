"""
NetSage AI — AI Diagnosis Engine
LLM integration via Google Gemini for network fault diagnosis.
Modular design: swap LLM provider by changing this module only.

Uses the new google-genai SDK (replacement for deprecated google-generativeai).
"""

import os
import json
from dotenv import load_dotenv
from pathlib import Path
from google import genai
from google.genai import types

from utils import (
    load_prompt, fill_prompt, parse_json_response,
    validate_diagnosis_json, PROMPTS_DIR
)

# Load environment variables
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MODEL_NAME = "gemini-3.6-flash"
MAX_RETRIES = 2
TEMPERATURE = 0.3  # Lower temperature for more deterministic outputs


def _get_api_key() -> str:
    """Retrieve the API key from environment, .env file, or streamlit session state."""
    # 1. Try Streamlit session state
    try:
        import streamlit as st
        if "gemini_api_key" in st.session_state and st.session_state["gemini_api_key"]:
            return st.session_state["gemini_api_key"]
    except Exception:
        pass

    # 2. Load from .env file
    try:
        env_path = Path(__file__).resolve().parent.parent / ".env"
        if env_path.exists():
            from dotenv import load_dotenv
            load_dotenv(env_path)
    except Exception:
        pass

    # 2.5 Load from .env.example file as a fallback
    try:
        env_ex_path = Path(__file__).resolve().parent.parent / ".env.example"
        if env_ex_path.exists():
            from dotenv import load_dotenv
            load_dotenv(env_ex_path)
    except Exception:
        pass

    # 3. Try environment variable
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key and api_key != "your_gemini_api_key_here":
        return api_key

    # 4. Fallback to check parent directory .env
    try:
        parent_env = Path(__file__).resolve().parent.parent.parent / ".env"
        if parent_env.exists():
            from dotenv import load_dotenv
            load_dotenv(parent_env)
            api_key = os.getenv("GEMINI_API_KEY", "")
            if api_key and api_key != "your_gemini_api_key_here":
                return api_key
    except Exception:
        pass

    return ""


def _get_client():
    """Get a configured Gemini client."""
    api_key = _get_api_key()
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY not set. Please set it in your .env file, "
            "as an environment variable, or enter it in the sidebar."
        )
    return genai.Client(api_key=api_key)


# ---------------------------------------------------------------------------
# Core Diagnosis
# ---------------------------------------------------------------------------

def diagnose(case: dict, additional_evidence: str = "") -> dict:
    """Run AI diagnosis on a troubleshooting case.
    
    Args:
        case: Dict with keys: symptom, topology, packet_tracer_notes, show_outputs
        additional_evidence: Any additional evidence gathered during adaptive diagnosis
        
    Returns:
        Parsed diagnosis dict following the required JSON schema,
        or an error dict if diagnosis fails.
    """
    try:
        client = _get_client()
    except ValueError as e:
        return _error_response(str(e))

    # Load and fill the diagnosis prompt
    template = load_prompt("diagnose_prompt.md")
    
    show_outputs = case.get("show_outputs", "")
    if additional_evidence:
        show_outputs += f"\n\n--- Additional Evidence ---\n{additional_evidence}"

    prompt = fill_prompt(
        template,
        symptom=case.get("symptom", ""),
        topology=case.get("topology", ""),
        packet_tracer_notes=case.get("packet_tracer_notes", ""),
        show_outputs=show_outputs
    )

    # Call the model with retries
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=TEMPERATURE,
                    max_output_tokens=4096,
                )
            )
            result = parse_json_response(response.text)

            if result is None:
                if attempt < MAX_RETRIES:
                    continue
                return _error_response(
                    f"Failed to parse JSON from AI response after {MAX_RETRIES + 1} attempts. "
                    f"Raw response: {response.text[:500]}"
                )

            # Validate the response
            is_valid, errors = validate_diagnosis_json(result)
            if not is_valid:
                if attempt < MAX_RETRIES:
                    continue
                # Return the result anyway with validation warnings
                result["_validation_warnings"] = errors
            
            return result

        except Exception as e:
            if attempt < MAX_RETRIES:
                continue
            return _error_response(f"AI diagnosis failed: {str(e)}")

    return _error_response("AI diagnosis failed after all retries")


# ---------------------------------------------------------------------------
# Hypothesis Generation
# ---------------------------------------------------------------------------

def generate_hypotheses(case: dict, additional_evidence: str = "") -> dict:
    """Generate competing hypotheses for a troubleshooting case.
    
    Args:
        case: Dict with case data
        additional_evidence: Any previously gathered evidence
        
    Returns:
        Parsed hypotheses dict following the hypothesis schema.
    """
    try:
        client = _get_client()
    except ValueError as e:
        return _error_response(str(e))

    template = load_prompt("hypothesis_prompt.md")
    
    show_outputs = case.get("show_outputs", "")
    if additional_evidence:
        show_outputs += f"\n\n--- Additional Evidence ---\n{additional_evidence}"

    prompt = fill_prompt(
        template,
        symptom=case.get("symptom", ""),
        topology=case.get("topology", ""),
        packet_tracer_notes=case.get("packet_tracer_notes", ""),
        show_outputs=show_outputs,
        additional_evidence=additional_evidence or "None"
    )

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=TEMPERATURE,
                    max_output_tokens=4096,
                )
            )
            result = parse_json_response(response.text)

            if result is None:
                if attempt < MAX_RETRIES:
                    continue
                return _error_response(
                    f"Failed to parse hypothesis JSON. Raw: {response.text[:500]}"
                )
            
            return result

        except Exception as e:
            if attempt < MAX_RETRIES:
                continue
            return _error_response(f"Hypothesis generation failed: {str(e)}")

    return _error_response("Hypothesis generation failed after all retries")


# ---------------------------------------------------------------------------
# Next Command Recommendation
# ---------------------------------------------------------------------------

def recommend_next_command(
    case: dict,
    hypotheses: list[dict],
    collected_evidence: str,
    commands_already_run: list[str]
) -> dict:
    """Recommend the next most useful diagnostic command.
    
    Args:
        case: Dict with case data
        hypotheses: List of current hypothesis dicts
        collected_evidence: All evidence gathered so far
        commands_already_run: List of commands already executed
        
    Returns:
        Dict with next_command, purpose, and alternatives.
    """
    try:
        client = _get_client()
    except ValueError as e:
        return _error_response(str(e))

    template = load_prompt("next_command_prompt.md")

    hypotheses_text = json.dumps(hypotheses, indent=2) if hypotheses else "None yet"
    commands_text = ", ".join(commands_already_run) if commands_already_run else "None"

    prompt = fill_prompt(
        template,
        symptom=case.get("symptom", ""),
        hypotheses=hypotheses_text,
        collected_evidence=collected_evidence,
        commands_already_run=commands_text
    )

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=TEMPERATURE,
                    max_output_tokens=2048,
                )
            )
            result = parse_json_response(response.text)

            if result is None:
                if attempt < MAX_RETRIES:
                    continue
                return _error_response(
                    f"Failed to parse next-command JSON. Raw: {response.text[:500]}"
                )
            
            return result

        except Exception as e:
            if attempt < MAX_RETRIES:
                continue
            return _error_response(f"Next command recommendation failed: {str(e)}")

    return _error_response("Next command recommendation failed after all retries")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _error_response(message: str) -> dict:
    """Create a standardized error response."""
    return {
        "root_cause": f"Error: {message}",
        "confidence": "Low",
        "osi_layer": "Unknown",
        "severity": "Unknown",
        "evidence": [],
        "supporting_hypotheses": [],
        "counter_hypotheses": [],
        "contradicting_evidence": [],
        "next_command": None,
        "fix_steps": [],
        "verification_steps": [],
        "insufficient_evidence": True,
        "_error": True,
        "_error_message": message
    }


def is_api_configured() -> tuple[bool, str]:
    """Check if the Gemini API key is properly configured.
    
    Returns:
        Tuple of (is_configured, message)
    """
    try:
        api_key = _get_api_key()
        if not api_key:
            return False, "GEMINI_API_KEY not set. Please configure it in the .env file or sidebar."
        return True, f"API key configured (ends with ...{api_key[-4:]})"
    except Exception as e:
        return False, f"Error checking API key: {e}"
