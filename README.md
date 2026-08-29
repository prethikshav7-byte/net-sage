# 🌐 NetSage AI

**Human-in-the-Loop AI Troubleshooting Assistant for Cisco-Style Lab Networks**

NetSage AI combines evidence from symptoms, topology notes, and Cisco show-command outputs with LLM-based reasoning and deterministic Python checks to diagnose network faults. Its distinguishing features are an **evidence-driven adaptive diagnostic path** and **counter-hypothesis testing**.

---

## 🏗️ Architecture

```
Cisco Packet Tracer / Lab Network
        │
        ▼
Troubleshooting Case: symptom + topology + show outputs
        │
        ▼
┌──────────────────────────────────────────────┐
│           NetSage AI (Streamlit)             │
│                                              │
│  ┌──────────────┐    ┌───────────────────┐   │
│  │ AI Diagnosis  │    │  Python Rule      │   │
│  │ Engine        │    │  Checker          │   │
│  │ (Gemini LLM)  │    │  (Deterministic)  │   │
│  └──────┬───────┘    └───────┬───────────┘   │
│         │                    │               │
│         ▼                    ▼               │
│  ┌──────────────────────────────────────┐    │
│  │   Hypothesis Engine                  │    │
│  │   + Counter-Hypothesis Testing       │    │
│  │   + Adaptive Diagnostic Path         │    │
│  └──────────────┬───────────────────────┘    │
│                 │                            │
│                 ▼                            │
│  ┌──────────────────────────────────────┐    │
│  │   Human Review: Accept / Edit / Reject│    │
│  └──────────────┬───────────────────────┘    │
│                 │                            │
│                 ▼                            │
│  ┌────────────────────────────────────────┐  │
│  │  Dashboard + Evaluation + RAI Log     │  │
│  └────────────────────────────────────────┘  │
└──────────────────────────────────────────────┘
```

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| **30+ Troubleshooting Cases** | VLAN, Gateway, DHCP, DNS, Routing, ACL, NAT, Wireless |
| **AI Diagnosis Engine** | Gemini LLM with structured JSON output |
| **Deterministic Rule Checker** | 6 independent checks (duplicate IP, wrong mask, gateway mismatch, interface down, missing VLAN, missing route) |
| **Counter-Hypothesis Testing** | Multiple competing hypotheses evaluated against evidence |
| **Adaptive Diagnostic Path** | Recommends next commands when evidence is insufficient |
| **Human-in-the-Loop Review** | Accept / Edit / Reject with mandatory reviewer comments |
| **Responsible AI Log** | 5+ documented cases of human corrections |
| **Interactive Dashboard** | Plotly charts for analytics and metrics |
| **Evaluation Pipeline** | Batch evaluation across all cases |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Google Gemini API key 

### Installation

```bash
# Navigate to the project
cd NetSage-AI

# Install dependencies
pip install -r requirements.txt

# Configure API key
copy .env.example .env
# Edit .env and add your GEMINI_API_KEY
```

### Run the Application

```bash
streamlit run src/app.py
```

The app will open at `http://localhost:8501`

---

## 📁 Project Structure

```
NetSage-AI/
├── data/
│   └── cases.csv                    # 30 troubleshooting cases
├── prompts/
│   ├── diagnose_prompt.md           # Main diagnosis prompt
│   ├── hypothesis_prompt.md         # Counter-hypothesis prompt
│   ├── next_command_prompt.md       # Adaptive path prompt
│   └── examples.md                  # Few-shot examples
├── src/
│   ├── app.py                       # Main Streamlit application
│   ├── ai_diagnosis.py              # Gemini LLM integration
│   ├── rule_checker.py              # Deterministic checks
│   ├── hypothesis_engine.py         # Counter-hypothesis testing
│   ├── diagnostic_path.py           # Adaptive diagnostic path
│   ├── evaluator.py                 # Evaluation pipeline
│   └── utils.py                     # Shared utilities
├── logs/
│   └── responsible_ai_log.csv       # Human correction records
├── outputs/
│   └── diagnosis_results.csv        # Stored results
├── dashboard/
│   └── dashboard.py                 # Dashboard charts
├── demo/
│   └── demo_notes.md                # Demo script
├── .streamlit/
│   └── config.toml                  # UI theme
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🔍 How It Works

### End-to-End Diagnostic Workflow

1. **User enters** symptom and available network evidence
2. **Evidence parsed** and structured
3. **Rule checker** runs 6 deterministic checks
4. **AI generates** initial competing hypotheses
5. **AI identifies** supporting and contradicting evidence for each
6. **If evidence insufficient** → recommends next diagnostic command
7. **User supplies** additional command output
8. **Hypotheses updated** with new evidence
9. **Final diagnosis** produced with evidence backing
10. **Human reviewer** Accepts, Edits, or Rejects
11. **Fix applied** manually in Packet Tracer
12. **Network verified** with ping/show commands
13. **Result logged** for evaluation and dashboard

### Proposed Novelty

**1. Evidence-Driven Adaptive Diagnostic Path**
Instead of immediately guessing the root cause, NetSage evaluates whether available evidence is sufficient. If not, it recommends the next most useful diagnostic command, ingests the output, and updates its diagnosis iteratively.

**2. Counter-Hypothesis Testing**
NetSage maintains competing hypotheses and actively looks for evidence that contradicts each one. This reduces premature diagnosis and makes reasoning more transparent.

---

## 🔧 Deterministic Rule Checker

| Check | Detection |
|-------|-----------|
| Duplicate IP | Same IP on multiple interfaces/devices |
| Wrong Subnet Mask | Mask inconsistent with network configuration |
| Gateway Mismatch | Default gateway outside host's subnet |
| Interface Down | Administratively down or down/down interfaces |
| Missing VLAN | Expected VLAN absent from switch configuration |
| Missing Route | Expected destination network missing from routing table |

---

## 📊 Dashboard Metrics

- Total troubleshooting cases and categories
- Severity distribution
- AI vs human agreement rate
- Rule checker confirmations
- Confidence distribution
- Accuracy by category
- Responsible AI correction count

---

## 🤖 AI Output Schema

```json
{
  "root_cause": "Description of the identified fault",
  "confidence": "High | Medium | Low",
  "osi_layer": "Layer 1-7",
  "severity": "High | Medium | Low",
  "evidence": ["Evidence from show outputs"],
  "supporting_hypotheses": [...],
  "counter_hypotheses": [...],
  "next_command": "Recommended next command or null",
  "fix_steps": ["Fix commands"],
  "verification_steps": ["Verification commands"],
  "insufficient_evidence": false
}
```

---

## 📋 Responsible AI

NetSage AI is designed with responsible AI principles:

- **Human-in-the-loop:** AI never auto-applies fixes
- **Transparency:** All evidence and reasoning is visible
- **Correction logging:** Human overrides are documented
- **Deterministic validation:** Rule checker operates independently of AI
- **Confidence reporting:** AI explicitly flags low confidence and insufficient evidence

---

## 🛠️ Technology Stack

| Component | Technology |
|-----------|------------|
| Interface | Streamlit |
| AI Engine | Google Gemini API |
| Rule Checker | Python (deterministic) |
| Data | CSV / Pandas |
| Visualization | Plotly |
| Language | Python 3.10+ |

---

## 📝 License

This project is developed for academic purposes as part of the Cisco NetSage AI problem statement.

---

## 👤 Author

Prethiksha V : URK25CS9030 — KITS AI Stream

Youtube link : https://youtu.be/Y_aJT1vEp-M   
