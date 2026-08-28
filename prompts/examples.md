# NetSage AI — Prompt Examples

## Example Diagnosis Flow

### Step 1: Initial case presentation

**Symptom:** PC in VLAN 20 cannot reach its default gateway.

**Topology:** Single switch SW1 with router R1 acting as gateway. PC1 on Fa0/5.

**Show Output:**
```
SW1#show vlan brief
VLAN Name                             Status    Ports
---- -------------------------------- --------- ----------------------------
1    default                          active    Fa0/1-4, Fa0/5, Fa0/6-24
20   Marketing                        active    
```

### Step 2: AI identifies that Fa0/5 is in VLAN 1, not VLAN 20

The AI should identify that port Fa0/5 is listed under VLAN 1 (default) and NOT under VLAN 20. This is the root cause.

### Step 3: AI recommends verification

```
show interfaces Fa0/5 switchport
```

### Step 4: Fix

```
SW1(config)#interface Fa0/5
SW1(config-if)#switchport mode access
SW1(config-if)#switchport access vlan 20
```

### Step 5: Verification

```
show vlan brief
ping from PC1 to default gateway
```

---

## Example Counter-Hypothesis

For the above case, counter-hypotheses might include:
- **Gateway interface down**: Rejected because the problem is at Layer 2 (wrong VLAN assignment)
- **Wrong IP on PC**: Partially considered but the show output directly confirms the VLAN mismatch
- **Trunk misconfiguration**: Not applicable since only one switch is involved

---

## Example Insufficient Evidence Case

If the symptom is "intermittent connectivity" with only `show ip interface brief` provided, the AI should:
1. Report confidence as "Low"
2. Set `insufficient_evidence` to `true`
3. Recommend `show interfaces` for error counters as the next command
4. Generate hypotheses but mark them all as needing more evidence
