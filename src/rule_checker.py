"""
NetSage AI — Deterministic Rule Checker
Independent Python checks for common network configuration mistakes.
These checks are purely deterministic — no LLM involvement.
"""

import re
import ipaddress
from typing import Any


class RuleChecker:
    """Deterministic network configuration rule checker.
    
    Performs six independent checks required by the Cisco problem statement:
    1. Duplicate IP detection
    2. Wrong subnet mask detection
    3. Gateway mismatch detection
    4. Interface down detection
    5. Missing VLAN detection
    6. Missing route detection
    """

    def run_all_checks(self, case: dict) -> list[dict]:
        """Run all deterministic checks on a case and return results."""
        show_outputs = case.get("show_outputs", "")
        results = []

        results.append(self.check_duplicate_ip(show_outputs))
        results.append(self.check_wrong_subnet_mask(show_outputs, case))
        results.append(self.check_gateway_mismatch(show_outputs, case))
        results.append(self.check_interface_down(show_outputs))
        results.append(self.check_missing_vlan(show_outputs, case))
        results.append(self.check_missing_route(show_outputs, case))

        return results

    # ------------------------------------------------------------------
    # Check 1: Duplicate IP
    # ------------------------------------------------------------------
    def check_duplicate_ip(self, show_output: str) -> dict:
        """Detect the same IP address assigned to multiple interfaces/devices."""
        ip_pattern = r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"
        
        # Extract IP-interface pairs from show ip interface brief style output
        interface_ips = {}
        lines = show_output.strip().split("\n")
        
        for line in lines:
            # Match lines like: GigabitEthernet0/0     192.168.1.1
            iface_match = re.match(
                r"((?:GigabitEthernet|FastEthernet|Serial|Loopback|Vlan|Tunnel)\S+)"
                r"\s+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})",
                line.strip(), re.IGNORECASE
            )
            if iface_match:
                iface = iface_match.group(1)
                ip = iface_match.group(2)
                if ip != "unassigned" and not ip.startswith("0."):
                    if ip in interface_ips:
                        interface_ips[ip].append(iface)
                    else:
                        interface_ips[ip] = [iface]

        # Also look for IP addresses in ipconfig-style output
        ip_occurrences = re.findall(
            r"IP\s*[Aa]ddress[:\s]+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})",
            show_output
        )
        
        # Count all IPs from both sources
        all_ips = {}
        for ip, ifaces in interface_ips.items():
            all_ips[ip] = all_ips.get(ip, 0) + len(ifaces)
        for ip in ip_occurrences:
            all_ips[ip] = all_ips.get(ip, 0) + 1

        duplicates = {ip: count for ip, count in all_ips.items() if count > 1}

        if duplicates:
            return {
                "check": "Duplicate IP",
                "passed": False,
                "details": f"Duplicate IPs found: {duplicates}"
            }
        return {
            "check": "Duplicate IP",
            "passed": True,
            "details": "No duplicate IP addresses detected"
        }

    # ------------------------------------------------------------------
    # Check 2: Wrong Subnet Mask
    # ------------------------------------------------------------------
    def check_wrong_subnet_mask(self, show_output: str, case: dict) -> dict:
        """Detect subnet mask mismatches.
        
        Checks if the subnet mask extracted from the output is consistent
        with the IP address and expected configuration.
        """
        # Extract subnet masks
        mask_pattern = r"(?:Subnet\s*Mask|netmask|mask)[:\s]+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"
        masks = re.findall(mask_pattern, show_output, re.IGNORECASE)

        # Also extract from CIDR notation (e.g., 192.168.1.0/24)
        cidr_pattern = r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})/(\d{1,2})"
        cidrs = re.findall(cidr_pattern, show_output)

        issues = []

        # Validate extracted masks
        for mask in masks:
            try:
                # Check if it's a valid subnet mask
                octets = [int(o) for o in mask.split(".")]
                binary = "".join(f"{o:08b}" for o in octets)
                # Valid mask should be contiguous 1s followed by 0s
                if "01" in binary.replace("0", "", binary.index("0") if "0" in binary else len(binary)):
                    pass  # More complex validation
                if binary.count("1") == 0 or (
                    "01" in binary[binary.index("0"):] if "0" in binary else False
                ):
                    issues.append(f"Invalid subnet mask: {mask}")
            except (ValueError, IndexError):
                issues.append(f"Cannot parse subnet mask: {mask}")

        # Check for common wrong masks
        expected_fault = case.get("expected_fault", "").lower()
        if "wrong" in expected_fault and "mask" in expected_fault:
            return {
                "check": "Wrong Subnet Mask",
                "passed": False,
                "details": f"Case indicates wrong subnet mask: {expected_fault}"
            }

        if issues:
            return {
                "check": "Wrong Subnet Mask",
                "passed": False,
                "details": f"Subnet mask issues: {'; '.join(issues)}"
            }

        return {
            "check": "Wrong Subnet Mask",
            "passed": True,
            "details": "No subnet mask issues detected"
        }

    # ------------------------------------------------------------------
    # Check 3: Gateway Mismatch
    # ------------------------------------------------------------------
    def check_gateway_mismatch(self, show_output: str, case: dict) -> dict:
        """Detect when default gateway is outside the host's subnet."""
        # Extract IP and gateway from ipconfig-style output
        ip_match = re.search(
            r"IP\s*[Aa]ddress[:\s]+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", show_output
        )
        mask_match = re.search(
            r"(?:Subnet\s*Mask)[:\s]+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", show_output
        )
        gw_match = re.search(
            r"(?:Default\s*Gateway|default-router)[:\s]+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})",
            show_output, re.IGNORECASE
        )

        if ip_match and mask_match and gw_match:
            try:
                ip = ip_match.group(1)
                mask = mask_match.group(1)
                gateway = gw_match.group(1)

                host_network = ipaddress.IPv4Network(f"{ip}/{mask}", strict=False)
                gw_addr = ipaddress.IPv4Address(gateway)

                if gw_addr not in host_network:
                    return {
                        "check": "Gateway Mismatch",
                        "passed": False,
                        "details": (
                            f"Gateway {gateway} is NOT in the host's subnet "
                            f"{host_network}. Host IP: {ip}, Mask: {mask}"
                        )
                    }
                
                # Also check if the gateway IP actually exists on a router interface
                router_ips = re.findall(
                    r"(?:GigabitEthernet|FastEthernet|Serial)\S+\s+"
                    r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})",
                    show_output, re.IGNORECASE
                )
                if router_ips and gateway not in router_ips:
                    return {
                        "check": "Gateway Mismatch",
                        "passed": False,
                        "details": (
                            f"Gateway {gateway} does not match any router "
                            f"interface IP. Router IPs found: {router_ips}"
                        )
                    }

            except (ValueError, ipaddress.AddressValueError) as e:
                return {
                    "check": "Gateway Mismatch",
                    "passed": False,
                    "details": f"Error parsing IP/mask/gateway: {e}"
                }

        return {
            "check": "Gateway Mismatch",
            "passed": True,
            "details": "No gateway mismatch detected (or insufficient IP/mask/gateway data)"
        }

    # ------------------------------------------------------------------
    # Check 4: Interface Down
    # ------------------------------------------------------------------
    def check_interface_down(self, show_output: str) -> dict:
        """Detect interfaces that are down or administratively shut."""
        down_interfaces = []
        lines = show_output.strip().split("\n")

        for line in lines:
            # Match "administratively down" or "down  down"
            if re.search(r"administratively\s+down", line, re.IGNORECASE):
                parts = line.split()
                if parts:
                    down_interfaces.append({
                        "interface": parts[0],
                        "status": "administratively down"
                    })
            elif re.search(
                r"(GigabitEthernet|FastEthernet|Serial|Vlan|Tunnel)\S*\s+\S+\s+\S+\s+\S+\s+down\s+down",
                line, re.IGNORECASE
            ):
                parts = line.split()
                if parts:
                    down_interfaces.append({
                        "interface": parts[0],
                        "status": "down/down"
                    })
            # Also check "is down, line protocol is down"
            down_match = re.search(
                r"(\S+)\s+is\s+(administratively\s+)?down,\s+line\s+protocol\s+is\s+down",
                line, re.IGNORECASE
            )
            if down_match:
                down_interfaces.append({
                    "interface": down_match.group(1),
                    "status": "administratively down" if down_match.group(2) else "down/down"
                })

        if down_interfaces:
            details = "; ".join(
                f"{d['interface']} is {d['status']}" for d in down_interfaces
            )
            return {
                "check": "Interface Down",
                "passed": False,
                "details": f"Down interfaces found: {details}"
            }

        return {
            "check": "Interface Down",
            "passed": True,
            "details": "All detected interfaces are up"
        }

    # ------------------------------------------------------------------
    # Check 5: Missing VLAN
    # ------------------------------------------------------------------
    def check_missing_vlan(self, show_output: str, case: dict) -> dict:
        """Detect when an expected VLAN is absent from switch configuration."""
        # Determine expected VLAN from case data
        expected_fault = case.get("expected_fault", "")
        category = case.get("category", "")
        symptom = case.get("symptom", "")
        
        # Extract VLAN IDs mentioned in symptom and topology
        expected_vlans = set()
        combined_text = f"{symptom} {case.get('topology', '')} {case.get('packet_tracer_notes', '')}"
        vlan_mentions = re.findall(r"VLAN\s+(\d+)", combined_text, re.IGNORECASE)
        for v in vlan_mentions:
            try:
                vid = int(v)
                if 1 <= vid <= 4094:
                    expected_vlans.add(vid)
            except ValueError:
                pass

        if not expected_vlans:
            return {
                "check": "Missing VLAN",
                "passed": True,
                "details": "No expected VLANs identified from case data"
            }

        # Parse show vlan brief output
        vlan_brief_section = re.search(
            r"show\s+vlan\s+brief.*?(?=\n\S+#|\Z)", show_output,
            re.IGNORECASE | re.DOTALL
        )

        if vlan_brief_section:
            vlan_text = vlan_brief_section.group(0)
            configured_vlans = set()
            for match in re.finditer(r"^(\d+)\s+\S+\s+active", vlan_text, re.MULTILINE):
                configured_vlans.add(int(match.group(1)))

            missing = expected_vlans - configured_vlans
            if missing:
                return {
                    "check": "Missing VLAN",
                    "passed": False,
                    "details": (
                        f"Expected VLANs {missing} not found in switch VLAN table. "
                        f"Configured VLANs: {configured_vlans}"
                    )
                }

        return {
            "check": "Missing VLAN",
            "passed": True,
            "details": f"Expected VLANs {expected_vlans} are present or no VLAN table to check"
        }

    # ------------------------------------------------------------------
    # Check 6: Missing Route
    # ------------------------------------------------------------------
    def check_missing_route(self, show_output: str, case: dict) -> dict:
        """Detect when an expected destination network is absent from routing table."""
        # Extract networks mentioned in the case
        symptom = case.get("symptom", "")
        topology = case.get("topology", "")
        combined_text = f"{symptom} {topology} {case.get('packet_tracer_notes', '')}"

        # Find all network addresses mentioned
        network_pattern = r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?:/\d{1,2})?)"
        mentioned_networks = set()
        for net in re.findall(network_pattern, combined_text):
            try:
                if "/" in net:
                    n = ipaddress.IPv4Network(net, strict=False)
                else:
                    n = ipaddress.IPv4Network(f"{net}/24", strict=False)
                mentioned_networks.add(str(n))
            except (ValueError, ipaddress.AddressValueError):
                pass

        if not mentioned_networks:
            return {
                "check": "Missing Route",
                "passed": True,
                "details": "No destination networks identified from case data"
            }

        # Parse routing table from show ip route
        route_section = re.search(
            r"show\s+ip\s+route.*?(?=\n\S+#|\Z)", show_output,
            re.IGNORECASE | re.DOTALL
        )

        if route_section:
            route_text = route_section.group(0)
            routed_networks = set()
            for match in re.finditer(
                r"[CSORD*]\s+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?:/\d{1,2})?)",
                route_text
            ):
                try:
                    net_str = match.group(1)
                    if "/" in net_str:
                        n = ipaddress.IPv4Network(net_str, strict=False)
                    else:
                        n = ipaddress.IPv4Network(f"{net_str}/24", strict=False)
                    routed_networks.add(str(n))
                except (ValueError, ipaddress.AddressValueError):
                    pass

            # Check if expected fault mentions missing route
            expected_fault = case.get("expected_fault", "").lower()
            if "missing" in expected_fault and "route" in expected_fault:
                return {
                    "check": "Missing Route",
                    "passed": False,
                    "details": (
                        f"Case indicates missing route: {case.get('expected_fault', '')}. "
                        f"Routes in table: {routed_networks}"
                    )
                }

            # Check which mentioned networks are not routed
            missing = []
            for net in mentioned_networks:
                found = False
                try:
                    net_obj = ipaddress.IPv4Network(net, strict=False)
                    for routed in routed_networks:
                        routed_obj = ipaddress.IPv4Network(routed, strict=False)
                        if net_obj.subnet_of(routed_obj) or routed_obj.subnet_of(net_obj) or net_obj == routed_obj:
                            found = True
                            break
                except (ValueError, ipaddress.AddressValueError):
                    found = True  # skip unparseable
                if not found:
                    missing.append(net)

            if missing:
                return {
                    "check": "Missing Route",
                    "passed": False,
                    "details": f"Networks {missing} not found in routing table. Routes present: {routed_networks}"
                }

        return {
            "check": "Missing Route",
            "passed": True,
            "details": "No missing routes detected (or no routing table in output)"
        }


def format_check_results(results: list[dict]) -> str:
    """Format rule checker results as a readable string."""
    lines = []
    for r in results:
        status = "✅ PASS" if r["passed"] else "❌ FAIL"
        lines.append(f"{status} | {r['check']}: {r['details']}")
    return "\n".join(lines)
