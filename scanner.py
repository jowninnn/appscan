import logging
import os
import sys
import contextlib

# Gerenciador de contexto para silenciar saídas de baixo nível (especialmente do Scapy no Windows)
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

# Silencia loggers conhecidos do Scapy
for logger_name in ["scapy", "scapy.runtime", "scapy.loading", "scapy.interactive"]:
    logging.getLogger(logger_name).setLevel(logging.ERROR)

# Importa o Scapy de forma silenciosa para evitar avisos de driver (WinPcap/Npcap)
with suppress_stdout_stderr():
    import scapy.all as scapy
    scapy.conf.verb = 0
    scapy.conf.interactive = False
    scapy.conf.log_level = logging.ERROR

import socket
import subprocess
import platform
import threading
from concurrent.futures import ThreadPoolExecutor

# Configuração de log da nossa aplicação - apenas informações úteis
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def get_local_ip():
    """Tenta obter o IP local da máquina de forma robusta."""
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
    """Gera o range da rede assumindo /24."""
    if ip == '127.0.0.1':
        return '192.168.1.0/24' # Chute padrão se estiver localhost
    
    ip_parts = ip.split('.')
    return f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.0/24"

def get_mac_from_arp(ip):
    """Tenta obter o MAC do endereço IP consultando a tabela ARP do sistema."""
    try:
        # Comando arp -a é comum em Windows e Linux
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

def ping_host(ip):
    """Tenta pingar um único host e obter seu MAC."""
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    command = ['ping', param, '1', '-w', '400', ip]
    try:
        result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if result.returncode == 0:
            mac = get_mac_from_arp(ip)
            if not mac:
                # Se não achou no ARP, gera um pseudo-MAC baseado no IP para não dar conflito no DB
                # Ex: 192.168.3.1 -> 00:00:c0:a8:03:01 (c0=192, a8=168, 03=3, 01=1)
                ip_hex = ''.join([f'{int(x):02x}' for x in ip.split('.')])
                mac = f"00:00:{ip_hex[:2]}:{ip_hex[2:4]}:{ip_hex[4:6]}:{ip_hex[6:8]}".lower()
            return {"ip": ip, "mac": mac}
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
    if not ip_range:
        local_ip = get_local_ip()
        ip_range = get_ip_range_from_ip(local_ip)
        logger.info(f"Detectado IP local: {local_ip}. Usando range: {ip_range}")

    logger.info(f"Iniciando scan na rede: {ip_range}")
    
    try:
        # Tenta Scapy (precisa de Npcap/Admin)
        # Silenciamos o stderr aqui porque o Scapy tenta subir serviços e logar erros brutos no Windows
        with suppress_stdout_stderr():
            answered_list = scapy.arping(ip_range, timeout=2, verbose=0)[0]
        
        devices = []
        for element in answered_list:
            device = {
                "ip": element[1].psrc,
                "mac": element[1].hwsrc
            }
            devices.append(device)
            logger.info(f"Dispositivo encontrado: {device}")
            
        if not devices:
            return ping_sweep(ip_range)
            
        return devices
        
    except Exception:
        # Qualquer erro no Scapy dispara o plano B silenciosamente
        return ping_sweep(ip_range)

if __name__ == "__main__":
    print(scan_network())
