import scapy.all as scapy
import socket

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('255.255.255.0', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

print(f"IP detectado pelo socket: {get_local_ip()}")
print("Interfaces detectadas pelo Scapy:")
try:
    print(scapy.get_if_list())
except Exception as e:
    print(f"Erro ao listar interfaces: {e}")

print("\nConfiguração atual do Scapy (conf.iface):")
print(scapy.conf.iface)

ip_range = "192.168.3.1/24"
print(f"\nTentando arping em {ip_range}...")
try:
    answered = scapy.arping(ip_range, timeout=2, verbose=True)[0]
    print(f"\nResultados: {len(answered)} dispositivos encontrados.")
    for sent, received in answered:
        print(f"IP: {received.psrc} - MAC: {received.hwsrc}")
except Exception as e:
    print(f"Erro durante arping: {e}")
