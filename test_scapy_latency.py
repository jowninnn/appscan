import scapy.all as scapy
ans, unans = scapy.srp(scapy.Ether(dst="ff:ff:ff:ff:ff:ff")/scapy.ARP(pdst="192.168.3.0/24"), timeout=2, verbose=0)
for s, r in ans:
    latency = (r.time - s.time) * 1000
    print(f"IP: {r.psrc}, MAC: {r.hwsrc}, Latency: {int(latency)}ms")
