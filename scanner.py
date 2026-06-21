import logging
import os
import sys
import contextlib

@contextlib.contextmanager
def suppress_stdout_stderr():
    with open(os.devnull, 'w') as devnull:
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        sys.stdout = devnull
        sys.stderr = devnull
        try:
            yield
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

for logger_name in ["scapy", "scapy.runtime", "scapy.loading", "scapy.interactive"]:
    logging.getLogger(logger_name).setLevel(logging.ERROR)

# Importação do scapy será feita de forma lazy para não atrasar a inicialização

import socket
import subprocess
import platform
import threading
from concurrent.futures import ThreadPoolExecutor
import re
try:
    from mac_vendor_lookup import MacLookup
    mac_lookup = MacLookup()

    def update_mac_vendors():
        try:
            mac_lookup.update_vendors()
        except:
            pass
            
    threading.Thread(target=update_mac_vendors, daemon=True).start()
except ImportError:
    mac_lookup = None

def get_vendor(mac):
    if not mac:
        return "Desconhecido"
    if mac_lookup:
        try:
            if hasattr(mac_lookup, 'lookup'):
                import asyncio
                if asyncio.iscoroutinefunction(mac_lookup.lookup):
                    try:
                        loop = asyncio.get_event_loop()
                    except RuntimeError:
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                    return loop.run_until_complete(mac_lookup.lookup(mac))
                else:
                    return mac_lookup.lookup(mac)
        except Exception:
            return "Desconhecido"
    return "Desconhecido"

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Tenta conectar a um IP externo (não precisa de internet de fato)
        s.connect(('8.8.8.8', 80))
        IP = s.getsockname()[0]
    except Exception:
        try:
            # Fallback para o nome do host
            IP = socket.gethostbyname(socket.gethostname())
        except Exception:
            IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def get_ip_range_from_ip(ip):
    if ip == '127.0.0.1':
        return '192.168.1.0/24'
    
    ip_parts = ip.split('.')
    return f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.0/24"

def get_mac_from_arp(ip):
    """Tenta obter o MAC do endereço IP consultando a tabela ARP do sistema."""
    try:
        output = subprocess.check_output(['arp', '-a', ip], stderr=subprocess.STDOUT, timeout=2).decode('utf-8', errors='ignore')
        # Procura por padrão de MAC (XX-XX-XX-XX-XX-XX ou XX:XX:XX:XX:XX:XX)
        import re
        mac_pattern = r'([0-9a-fA-F]{2}[:-]){5}([0-9a-fA-F]{2})'
        match = re.search(mac_pattern, output)
        if match:
            return match.group(0).replace('-', ':').lower()
    except Exception:
        pass
    return None

def get_local_mac():
    import uuid
    mac_num = hex(uuid.getnode()).replace('0x', '').upper()
    mac_num = mac_num.zfill(12)
    return ':'.join(mac_num[i: i + 2] for i in range(0, 11, 2)).lower()

def ping_host(ip):
    """Tenta pingar um único host e obter seu MAC."""
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    command = ['ping', param, '1', '-w', '400', ip]
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if result.returncode == 0:
            if ip == get_local_ip():
                mac = get_local_mac()
            else:
                mac = get_mac_from_arp(ip)
            
            if not mac:
                try:
                    with suppress_stdout_stderr():
                        import scapy.all as scapy
                        scapy.conf.verb = 0
                        mac = scapy.getmacbyip(ip)
                except:
                    pass

            output = result.stdout.decode('cp850', errors='ignore')
            latency = "N/A"
            match = re.search(r'(tempo|time)([=<])([0-9]+)ms', output, re.IGNORECASE)
            if match:
                prefix = "<" if match.group(2) == "<" else ""
                latency = f"{prefix}{match.group(3)}ms"

            return {"ip": ip, "mac": mac, "latency": latency, "vendor": get_vendor(mac)}
    except Exception:
        pass
    return None

def ping_sweep(ip_range):
    """Realiza um scan via ping redundante se o Scapy falhar."""
    logger.info(f"Iniciando Ping Sweep em {ip_range}...")
    # Analisa o range (ex: 192.168.3.0/24)
    ip_base = '.'.join(ip_range.split('/') [0].split('.')[:3])
    ips = [f"{ip_base}.{i}" for i in range(1, 255)]
    
    devices = []
    with ThreadPoolExecutor(max_workers=60) as executor:
        results = list(executor.map(ping_host, ips))
        devices = [r for r in results if r]
        
    logger.info(f"Ping Sweep finalizado. {len(devices)} dispositivos encontrados.")
    return devices

def scan_network(ip_range=None):
    """
    Escaneia a rede. Tenta ARP (Scapy) primeiro, se falhar usa Ping Sweep.
    """
    local_ip = get_local_ip()
    if not ip_range:
        ip_range = get_ip_range_from_ip(local_ip)
        logger.info(f"Detectado IP local: {local_ip}. Usando range: {ip_range}")

    logger.info(f"Iniciando scan na rede: {ip_range}")
    
    devices = []
    try:
        with suppress_stdout_stderr():
            import scapy.all as scapy
            scapy.conf.verb = 0
            answered_list = scapy.arping(ip_range, timeout=2, verbose=0)[0]
        
        for element in answered_list:
            device = {
                "ip": element[1].psrc,
                "mac": element[1].hwsrc,
                "latency": "<1ms",
                "vendor": get_vendor(element[1].hwsrc)
            }
            devices.append(device)
            logger.info(f"Dispositivo encontrado: {device}")
            
        if not devices:
            devices = ping_sweep(ip_range)
            
    except Exception:
        # Qualquer erro no Scapy dispara o plano B silenciosamente
        devices = ping_sweep(ip_range)

    # Garante que o próprio servidor (IP local) esteja na lista
    if local_ip and local_ip != '127.0.0.1':
        if not any(d['ip'] == local_ip for d in devices):
            logger.info(f"Adicionando o próprio servidor ({local_ip}) ao scan.")
            local_info = ping_host(local_ip)
            if local_info:
                devices.append(local_info)
            else:
                local_mac = get_local_mac()
                devices.append({
                    "ip": local_ip,
                    "mac": local_mac,
                    "latency": "<1ms",
                    "vendor": get_vendor(local_mac)
                })

    return devices

if __name__ == "__main__":
    print(scan_network())
