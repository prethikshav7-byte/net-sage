# NetSage AI — Demo Script (5–10 Minutes)

## Overview
This demo walks through a complete NetSage AI troubleshooting cycle: broken network → AI diagnosis → evidence gathering → human review → fix → verification.

---

## Demo Case: CASE-001 (VLAN Trunk Issue)

### 1. Open Packet Tracer (30 seconds)
- Open the pre-built topology: two switches (SW1, SW2) connected via trunk
- PC1 on SW1 Fa0/1 (VLAN 10), PC2 on SW2 Fa0/1 (VLAN 10)
- **Deliberate fault:** VLAN 10 is excluded from the trunk allowed VLAN list

### 2. Show the Symptom (30 seconds)
- Ping from PC1 to PC2 → **FAILS**
- "The user reports that two PCs in the same VLAN on different switches cannot communicate"

### 3. Gather Evidence in Packet Tracer (1 minute)
Run these commands and copy the output:
```
SW1#show vlan brief
SW1#show interfaces trunk
SW2#show vlan brief
```

### 4. Launch NetSage AI (30 seconds)
```bash
cd NetSage-AI
streamlit run src/app.py
```
- Navigate to the **Diagnose** page
- Select **CASE-001** from the dropdown (or paste the evidence manually)

### 5. Run Deterministic Rule Checker (30 seconds)
- Click **"Run Rule Checker"**
- Show the 6 checks running
- Point out any FAIL results (Missing VLAN check may flag the issue)

### 6. Run AI Diagnosis (1 minute)
- Click **"Run AI Diagnosis"**
- Show the AI response:
  - **Root Cause:** VLAN 10 not allowed on trunk
  - **Confidence:** High
  - **OSI Layer:** Layer 2
  - **Evidence:** References the actual show output
- Expand **Supporting Hypotheses** — show the AI considered trunk, VLAN assignment, etc.
- Expand **Rejected Hypotheses** — show what alternatives were ruled out and why

### 7. Demonstrate Adaptive Diagnostic Path (1 minute)
- If evidence were insufficient, show the **"Additional Evidence Needed"** section
- Show that NetSage recommends a specific next command
- Explain: "The system doesn't guess — it asks for more evidence"

### 8. Show Counter-Hypothesis Testing (30 seconds)
- Point out the **counter-hypotheses** section
- "NetSage considered trunk down, VLAN not created, and wrong encapsulation"
- "Each was rejected with specific evidence"

### 9. Human Review (30 seconds)
- Click **"Accept"** (or "Edit" to demonstrate correction)
- Add a reviewer comment: "Diagnosis matches the evidence"
- Show the confirmation message

### 10. Apply Fix in Packet Tracer (1 minute)
- Show the recommended fix commands:
  ```
  SW1(config)#interface Fa0/24
  SW1(config-if)#switchport trunk allowed vlan add 10
  ```
- Apply in Packet Tracer
- Verify: `show interfaces trunk` → VLAN 10 now in allowed list
- Verify: Ping from PC1 to PC2 → **SUCCESS**

### 11. Show Dashboard (1 minute)
- Navigate to **Dashboard** page
- Show:
  - Cases by category chart
  - Severity distribution
  - AI vs human agreement
  - Rule checker results

### 12. Show Responsible AI Log (30 seconds)
- Navigate to **Responsible AI Log**
- Show the 5 pre-populated corrections
- "These document cases where the AI was wrong and a human corrected it"
- "This is essential for responsible AI deployment"

---

## Key Points to Emphasize

1. **Human-in-the-loop:** The AI never auto-fixes. A human must Accept, Edit, or Reject.
2. **Evidence-driven:** The system bases diagnosis on actual show outputs, not guesses.
3. **Adaptive path:** When evidence is insufficient, it asks for more (novel feature).
4. **Counter-hypothesis testing:** Multiple causes are considered and explicitly rejected (novel feature).
5. **Deterministic validation:** Rule checker provides independent, non-AI verification.
6. **Responsible AI:** All corrections are logged and tracked.

---

## Backup Cases for Demo

If CASE-001 doesn't demonstrate a specific feature well, use:
- **CASE-005 (Gateway):** Shows gateway mismatch detection
- **CASE-015 (Routing):** Shows missing route detection
- **CASE-020 (ACL):** Shows ACL analysis
- **CASE-008 (DHCP):** Shows DHCP troubleshooting with insufficient evidence scenario
