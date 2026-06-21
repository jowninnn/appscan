from flask import Flask, render_template, jsonify, request, redirect, url_for, session, flash
from functools import wraps
from database import db
from models import Device, User, AuditLog, AppConfig, DeviceGroup, Notification, HiddenLog, SpeedtestResult
from scanner import scan_network, ping_host
from datetime import datetime
import os
import sys
import threading
import time
import requests
import io
import csv
import string
import random
import webbrowser

def get_resource_path():
    """Retorna o caminho dos recursos empacotados (templates, static)."""
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.abspath(os.path.dirname(__file__))

def get_data_path():
    """Retorna o caminho para dados persistentes (banco de dados)."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.dirname(__file__))

def generate_recovery_code():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=10))

# Configura Flask com caminhos corretos para modo empacotado
resource_dir = get_resource_path()
app = Flask(__name__,
            template_folder=os.path.join(resource_dir, 'templates'),
            static_folder=os.path.join(resource_dir, 'static'))
app.secret_key = 'uma_chave_super_secreta'

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def log_action(action, details=None):
    if 'username' in session:
        log = AuditLog(username=session['username'], action=action, details=details)
        db.session.add(log)
        db.session.commit()

def system_log(action, details=None):
    log = AuditLog(username='Sistema', action=action, details=details)
    db.session.add(log)
    db.session.commit()

def _do_send_webhook(device_data, webhook_url, message_template=None):
    try:
        mac_str = device_data.get('mac', 'Desconhecido')
        vendor_str = device_data.get('vendor', 'Desconhecido')
        ip_str = device_data.get('ip', 'Desconhecido')
        hostname_str = device_data.get('hostname', 'Desconhecido')
        
        if not message_template:
            message_template = "🚨 **Novo Dispositivo Encontrado!**\n**IP:** {ip}\n**MAC:** {mac}\n**Fabricante:** {vendor}"
            
        final_message = message_template.replace('{ip}', ip_str).replace('{mac}', mac_str).replace('{vendor}', vendor_str).replace('{hostname}', hostname_str)
        
        payload = {
            "content": final_message
        }
        headers = {'User-Agent': 'NetwatchBot/1.0'}
        res = requests.post(webhook_url, json=payload, headers=headers, timeout=5)
        res.raise_for_status()
    except Exception as e:
        print(f"Webhook error: {e}")

def send_webhook(device_data, webhook_url, message_template=None):
    if not webhook_url: return
    threading.Thread(target=_do_send_webhook, args=(device_data, webhook_url, message_template), daemon=True).start()

def background_scanner():
    while True:
        interval = 60
        with app.app_context():
            config = AppConfig.query.first()
            if config and config.scan_interval >= 15:
                interval = config.scan_interval
                
            found_devices = scan_network()
            found_macs = {d['mac']: d for d in found_devices if d.get('mac')}
            found_ips = {d['ip']: d for d in found_devices}
            
            all_devices = Device.query.all()
            devices_by_mac = {d.mac: d for d in all_devices if d.mac}
            devices_by_ip = {d.ip: d for d in all_devices}
            
            for dev in all_devices:
                is_found = False
                if dev.mac and dev.mac in found_macs:
                    is_found = True
                elif dev.ip in found_ips:
                    is_found = True
                    
                if not is_found and dev.is_online:
                    dev.is_online = False
                    dev.latency = 'N/A'
                    system_log('Offline', f'{dev.hostname or "Desconhecido"} ({dev.ip}) desconectou.')
                    notif = Notification(device_name=dev.hostname or "Desconhecido", device_ip=dev.ip, group_name=dev.group_name or 'Geral', status='Offline')
                    db.session.add(notif)
                    offline_msg = getattr(config, 'webhook_message_offline', None)
                    if offline_msg:
                        send_webhook({'ip': dev.ip, 'mac': dev.mac, 'vendor': dev.vendor, 'hostname': dev.hostname}, config.webhook_url, offline_msg)
            
            for device_data in found_devices:
                device = None
                if device_data.get('mac') and device_data['mac'] in devices_by_mac:
                    device = devices_by_mac[device_data['mac']]
                if not device and device_data['ip'] in devices_by_ip:
                    device = devices_by_ip[device_data['ip']]
                    
                if device:
                    if not device.is_online:
                        device.is_online = True
                        system_log('Online', f'{device.hostname or "Desconhecido"} ({device_data["ip"]}) conectou.')
                        notif = Notification(device_name=device.hostname or "Desconhecido", device_ip=device.ip, group_name=device.group_name or 'Geral', status='Online')
                        db.session.add(notif)
                        online_msg = getattr(config, 'webhook_message_online', None)
                        if online_msg:
                            send_webhook({'ip': device_data['ip'], 'mac': device.mac, 'vendor': device.vendor, 'hostname': device.hostname}, config.webhook_url, online_msg)
                    device.ip = device_data['ip']
                    device.last_seen = datetime.now()
                    device.latency = device_data.get('latency', device.latency)
                    if device_data.get('mac') and not device.mac:
                        device.mac = device_data['mac']
                else:
                    new_device = Device(mac=device_data.get('mac'), ip=device_data['ip'], hostname='Novo Dispositivo', is_online=True, latency=device_data.get('latency', 'N/A'), vendor=device_data.get('vendor', 'Desconhecido'))
                    db.session.add(new_device)
                    # Adiciona aos dicionários para evitar duplicatas em tempo de execução, caso o IP mude no mesmo scan (raro, mas seguro)
                    if new_device.mac: devices_by_mac[new_device.mac] = new_device
                    devices_by_ip[new_device.ip] = new_device
                    
                    system_log('Encontrado', f'Novo dispositivo em {device_data["ip"]}')
                    send_webhook(device_data, config.webhook_url, getattr(config, 'webhook_message', None))
            db.session.commit()
        for _ in range(interval // 5):
            time.sleep(5)

# Configuração do Banco de Dados
db_path = os.path.join(get_data_path(), 'network_monitor.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

@app.context_processor
def inject_user():
    user = None
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
    return dict(current_user=user)

def get_device_icon(hostname, vendor):
    text = f"{hostname} {vendor}".lower()
    if any(x in text for x in ['phone', 'iphone', 'samsung', 'motorola', 'xiaomi', 'celular', 'mobile']):
        return 'fas fa-mobile-alt'
    if any(x in text for x in ['tv', 'roku', 'smart', 'chromecast', 'lg', 'samsung tv']):
        return 'fas fa-tv'
    if any(x in text for x in ['router', 'roteador', 'tplink', 'd-link', 'cisco', 'intelbras', 'gateway']):
        return 'fas fa-wifi'
    if any(x in text for x in ['desktop', 'pc', 'windows', 'linux', 'mac', 'computador']):
        return 'fas fa-desktop'
    if any(x in text for x in ['server', 'servidor', 'nas', 'storage']):
        return 'fas fa-server'
    if any(x in text for x in ['printer', 'impressora', 'epson', 'hp']):
        return 'fas fa-print'
    return 'fas fa-network-wired'

app.jinja_env.globals.update(get_device_icon=get_device_icon)

@app.route('/')
@login_required
def index():
    devices = Device.query.order_by(Device.group_name.asc(), Device.hostname.asc(), Device.last_seen.desc()).all()
    known_devices_by_group = {}
    recent_devices = []
    
    all_group_objs = DeviceGroup.query.order_by(DeviceGroup.name.asc()).all()
    sorted_all_groups = [g.name for g in all_group_objs]
    
    for g_name in sorted_all_groups:
        known_devices_by_group[g_name] = []
    
    for d in devices:
        if d.hostname and d.hostname not in ['Novo Dispositivo', 'Desconhecido']:
            group = d.group_name or 'Geral'
            if group not in known_devices_by_group:
                known_devices_by_group[group] = []
            known_devices_by_group[group].append(d)
        else:
            recent_devices.append(d)
            
    sorted_groups = sorted(known_devices_by_group.keys())
    sorted_known_devices_by_group = {g: known_devices_by_group[g] for g in sorted_groups}
            
    return render_template('index.html', known_devices_by_group=sorted_known_devices_by_group, new_devices=recent_devices, all_groups=sorted_all_groups, all_group_objs=all_group_objs, current_time=datetime.now())

@app.route('/scan', methods=['POST'])
@admin_required
def run_scan():
    """Executa o scan e atualiza o banco de dados."""
    found_devices = scan_network()

    #Testes para verificar melhor opção
    
    # Marcamos todos como offline inicialmente? 
    # Estratégia: Update nos que achamos, e verificar os que não achamos.
    # Por simplicidade: Assumimos que o scan é completo.
    # Mas ARP pode falhar. Vamos apenas atualizar 'last_seen' e 'is_online' dos encontrados.
    # E para os não encontrados? Idealmente teríamos que marcar como offline se passou muito tempo.
    
    # Vamos marcar todos como 'talvez offline' antes? Não, melhor marcar os encontrados como online agora.
    
    # Mapa de IPs encontrados para processamento rápido
    found_macs = {d['mac']: d for d in found_devices if d.get('mac')}
    found_ips = {d['ip']: d for d in found_devices}
    
    all_devices = Device.query.all()
    devices_by_mac = {d.mac: d for d in all_devices if d.mac}
    devices_by_ip = {d.ip: d for d in all_devices}
    
    # Atualiza existentes e marca novos
    for device_data in found_devices:
        device = None
        if device_data.get('mac') and device_data['mac'] in devices_by_mac:
            device = devices_by_mac[device_data['mac']]
        if not device and device_data['ip'] in devices_by_ip:
            device = devices_by_ip[device_data['ip']]
            
        if device:
            if not device.is_online:
                device.is_online = True
                system_log('Online', f'{device.hostname or "Desconhecido"} ({device_data["ip"]}) conectou.')
                notif = Notification(device_name=device.hostname or "Desconhecido", device_ip=device.ip, group_name=device.group_name or 'Geral', status='Online')
                db.session.add(notif)
                config = AppConfig.query.first()
                online_msg = getattr(config, 'webhook_message_online', None) if config else None
                if online_msg:
                    send_webhook({'ip': device_data['ip'], 'mac': device.mac, 'vendor': device.vendor, 'hostname': device.hostname}, config.webhook_url, online_msg)
            device.ip = device_data['ip']
            device.last_seen = datetime.now()
            device.latency = device_data.get('latency', device.latency)
            if device_data.get('mac') and not device.mac:
                device.mac = device_data['mac']
        else:
            config = AppConfig.query.first()
            new_device = Device(
                mac=device_data.get('mac'),
                ip=device_data['ip'],
                hostname='Novo Dispositivo',
                is_online=True,
                latency=device_data.get('latency', 'N/A'),
                vendor=device_data.get('vendor', 'Desconhecido')
            )
            db.session.add(new_device)
            # Adiciona aos dicionários locais
            if new_device.mac: devices_by_mac[new_device.mac] = new_device
            devices_by_ip[new_device.ip] = new_device
            
            system_log('Encontrado', f'Novo dispositivo em {device_data["ip"]}')
            send_webhook(device_data, config.webhook_url if config else None, config.webhook_message if config and hasattr(config, 'webhook_message') else None)
    
    # Opcional: Marcar como offline dispositivos não vistos neste scan
    for dev in all_devices:
        is_found = False
        if dev.mac and dev.mac in found_macs:
            is_found = True
        elif dev.ip in found_ips:
            is_found = True
            
        if not is_found and dev.is_online:
            dev.is_online = False
            dev.latency = 'N/A'
            system_log('Offline', f'{dev.hostname or "Desconhecido"} ({dev.ip}) desconectou.')
            notif = Notification(device_name=dev.hostname or "Desconhecido", device_ip=dev.ip, group_name=dev.group_name or 'Geral', status='Offline')
            db.session.add(notif)
            config = AppConfig.query.first()
            offline_msg = getattr(config, 'webhook_message_offline', None) if config else None
            if offline_msg:
                send_webhook({'ip': dev.ip, 'mac': dev.mac, 'vendor': dev.vendor, 'hostname': dev.hostname}, config.webhook_url, offline_msg)
    
    db.session.commit()
    return jsonify({'status': 'success', 'count': len(found_devices)})

@app.route('/scan_device/<int:device_id>', methods=['POST'])
@login_required
def scan_device(device_id):
    device = Device.query.get_or_404(device_id)
    result = ping_host(device.ip)
    if result:
        device.last_seen = datetime.now()
        device.is_online = True
        device.latency = result.get('latency', device.latency)
        if result['mac'] and result['mac'] != device.mac:
            device.mac = result['mac']
    else:
        device.is_online = False
        device.latency = 'N/A'
    
    
    db.session.commit()
    log_action('Atualizou Status', f'Verificou o dispositivo {device.ip}')
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({
            'is_online': device.is_online,
            'mac': device.mac,
            'last_seen': device.last_seen.strftime('%d/%m/%Y %H:%M:%S'),
            'latency': device.latency
        })
        
    flash(f"Status do dispositivo {device.ip} atualizado.", "success")
    return redirect(url_for('index'))

@app.route('/update_device/<int:device_id>', methods=['POST'])
@admin_required
def update_device(device_id):
    device = Device.query.get_or_404(device_id)
    new_name = request.form.get('hostname')
    new_group = request.form.get('group_name')
    new_icon = request.form.get('icon')
    changed = False
    
    if new_name and new_name != device.hostname:
        if new_name.lower() != 'novo dispositivo':
            existing = Device.query.filter(db.func.lower(Device.hostname) == new_name.lower(), Device.id != device.id).first()
            if existing:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'status': 'error', 'message': f'O nome "{new_name}" já está em uso por outro dispositivo.'})
                flash(f'O nome "{new_name}" já está em uso por outro dispositivo.', 'warning')
                return redirect(url_for('index'))
                
        old_name = device.hostname
        device.hostname = new_name
        changed = True
        log_action('Renomeou Dispositivo', f'De "{old_name or "Desconhecido"}" para "{new_name}" ({device.ip})')
        
    if new_group is not None:
        group_val = new_group.strip()
        if group_val == '':
            group_val = 'Geral'
        if group_val != device.group_name:
            device.group_name = group_val
            changed = True
            
    if new_icon is not None and new_icon != device.icon:
        device.icon = new_icon if new_icon else None
        changed = True
            
    if changed:
        db.session.commit()
        
    return redirect(url_for('index'))

@app.route('/create_group', methods=['POST'])
@admin_required
def create_group():
    new_group = request.form.get('group_name')
    if new_group:
        new_group = new_group.strip()
        if new_group:
            existing = DeviceGroup.query.filter(db.func.lower(DeviceGroup.name) == new_group.lower()).first()
            if not existing:
                group = DeviceGroup(name=new_group)
                db.session.add(group)
                db.session.commit()
                log_action('Criou Grupo', f'Criou o grupo "{new_group}"')
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'status': 'success', 'message': f'Grupo "{new_group}" criado com sucesso.'})
                flash(f'Grupo "{new_group}" criado com sucesso.', 'success')
            else:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify({'status': 'error', 'message': 'Já existe um grupo com este nome.'})
                flash('Já existe um grupo com este nome.', 'danger')
        else:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'status': 'error', 'message': 'Nome de grupo inválido.'})
            flash('Nome de grupo inválido.', 'danger')
    return redirect(url_for('index'))

@app.route('/delete_device/<int:device_id>', methods=['POST'])
@admin_required
def delete_device(device_id):
    device = Device.query.get_or_404(device_id)
    ip_deleted = device.ip
    db.session.delete(device)
    db.session.commit()
    log_action('Esqueceu Dispositivo', f'Removeu o dispositivo {ip_deleted}')
    return redirect(url_for('index'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            log_action('Login', 'Sessão iniciada')
            return redirect(url_for('index'))
        else:
            flash('Usuário ou senha incorretos.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        username = request.form.get('username')
        recovery_code = request.form.get('recovery_code')
        new_password = request.form.get('new_password')
        user = User.query.filter_by(username=username, recovery_code=recovery_code).first()
        if user and recovery_code:
            user.set_password(new_password)
            user.recovery_code = generate_recovery_code()
            db.session.commit()
            flash('Senha redefinida com sucesso. Faça login.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Usuário ou Senha de Criptografia incorretos.', 'danger')
    return render_template('forgot_password.html')

@app.route('/users')
@admin_required
def users():
    all_users = User.query.all()
    return render_template('users.html', users=all_users)

@app.route('/create_user', methods=['POST'])
@admin_required
def create_user():
    username = request.form.get('username')
    password = request.form.get('password')
    role = request.form.get('role')
    
    existing = User.query.filter(db.func.lower(User.username) == username.lower()).first()
    if existing:
        flash('Um usuário com este nome já existe.', 'danger')
    else:
        new_user = User(username=username, role=role)
        new_user.set_password(password)
        new_user.recovery_code = generate_recovery_code()
        db.session.add(new_user)
        db.session.commit()
        log_action('Criou Usuário', f'Criou conta para {username} ({role})')
        flash(f'Usuário {username} criado. Senha de Criptografia: {new_user.recovery_code}', 'success')
    return redirect(url_for('users'))

@app.route('/delete_user/<int:user_id>', methods=['POST'])
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == session.get('user_id'):
        flash('Você não pode excluir a si mesmo.', 'danger')
    else:
        username_deleted = user.username
        db.session.delete(user)
        db.session.commit()
        log_action('Excluiu Usuário', f'Removeu a conta {username_deleted}')
        flash(f'Usuário {user.username} excluído.', 'success')
    return redirect(url_for('users'))

@app.route('/change_password/<int:user_id>', methods=['POST'])
@admin_required
def change_password(user_id):
    user = User.query.get_or_404(user_id)
    new_password = request.form.get('new_password')
    if new_password:
        user.set_password(new_password)
        user.recovery_code = generate_recovery_code()
        db.session.commit()
        log_action('Alterou Senha', f'Mudou a senha de {user.username}')
        flash(f'Senha atualizada para o usuário {user.username}. Nova Senha de Criptografia: {user.recovery_code}', 'success')
    return redirect(url_for('users'))

@app.route('/logs')
@admin_required
def logs():
    all_logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(100).all()
    return render_template('logs.html', logs=all_logs)

@app.route('/api/events')
@login_required
def api_events():
    last_check_str = request.args.get('last_check')
    if not last_check_str:
        return jsonify([])
    try:
        last_check = datetime.fromtimestamp(float(last_check_str) / 1000.0)
    except:
        return jsonify([])
        
    new_logs = AuditLog.query.filter(AuditLog.timestamp > last_check, AuditLog.username == 'Sistema').order_by(AuditLog.timestamp.asc()).all()
    
    events = []
    for log in new_logs:
        events.append({
            'action': log.action,
            'details': log.details,
            'timestamp': log.timestamp.timestamp() * 1000
        })
    return jsonify(events)

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    config = AppConfig.query.first()
    if request.method == 'POST':
        if session.get('role') != 'admin':
            flash('Apenas administradores podem mudar as configurações do sistema.', 'danger')
            return redirect(url_for('settings'))
            
        new_interval = request.form.get('interval', type=int)
        new_webhook = request.form.get('webhook_url')
        new_message = request.form.get('webhook_message')
        new_msg_online = request.form.get('webhook_message_online')
        new_msg_offline = request.form.get('webhook_message_offline')
        new_port = request.form.get('app_port', type=int)
        
        if new_interval and new_interval >= 15:
            if not config:
                config = AppConfig(scan_interval=new_interval, webhook_url=new_webhook, webhook_message=new_message, webhook_message_online=new_msg_online, webhook_message_offline=new_msg_offline, app_port=new_port)
                db.session.add(config)
            else:
                config.scan_interval = new_interval
                config.webhook_url = new_webhook if new_webhook else None
                config.webhook_message = new_message if new_message else None
                config.webhook_message_online = new_msg_online if new_msg_online else None
                config.webhook_message_offline = new_msg_offline if new_msg_offline else None
                if new_port and new_port >= 1024 and new_port <= 65535:
                    config.app_port = new_port
            
            if new_port and (new_port < 1024 or new_port > 65535):
                flash('Porta inválida. Deve ser entre 1024 e 65535.', 'warning')
                return redirect(url_for('settings'))
                
            db.session.commit()
            log_action('Alterou Configuração', f'Intervalo: {new_interval}s, Webhook atualizado e Porta definida para {config.app_port}.')
            flash('Configurações atualizadas com sucesso. (Mudanças na porta requerem reiniciar o servidor)', 'success')
        else:
            flash('O tempo mínimo de atualização é 15 segundos.', 'warning')
        return redirect(url_for('settings'))
    return render_template('settings.html', config=config)

@app.route('/api/update_preferences', methods=['POST'])
@login_required
def update_preferences():
    user = User.query.get(session['user_id'])
    data = request.json
    if not data:
        return jsonify({'status': 'error'})
        
    if 'theme' in data:
        user.theme = data['theme']
    if 'sound_muted' in data:
        user.sound_muted = data['sound_muted']
    if 'sound_volume' in data:
        user.sound_volume = int(data['sound_volume'])
        
    db.session.commit()
    return jsonify({'status': 'success'})

@app.route('/notifications')
@login_required
def notifications():
    user_id = session.get('user_id')
    hidden_logs = HiddenLog.query.filter_by(user_id=user_id).all()
    hidden_ids = [h.log_id for h in hidden_logs]
    
    if hidden_ids:
        all_notifs = AuditLog.query.filter(AuditLog.id.notin_(hidden_ids), AuditLog.username == 'Sistema').order_by(AuditLog.timestamp.desc()).limit(200).all()
    else:
        all_notifs = AuditLog.query.filter(AuditLog.username == 'Sistema').order_by(AuditLog.timestamp.desc()).limit(200).all()
        
    return render_template('notifications.html', notifications=all_notifs)

@app.route('/hide_notification/<int:log_id>', methods=['POST'])
@login_required
def hide_notification(log_id):
    user_id = session.get('user_id')
    if not HiddenLog.query.filter_by(user_id=user_id, log_id=log_id).first():
        db.session.add(HiddenLog(user_id=user_id, log_id=log_id))
        db.session.commit()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'status': 'success'})
    return redirect(url_for('notifications'))

@app.route('/delete_group/<int:group_id>', methods=['POST'])
@admin_required
def delete_group(group_id):
    group = DeviceGroup.query.get_or_404(group_id)
    if group.name.lower() == 'geral':
        flash('O grupo Geral padrão não pode ser excluído.', 'danger')
        return redirect(url_for('index'))
        
    devices = Device.query.filter_by(group_name=group.name).all()
    for dev in devices:
        dev.group_name = 'Geral'
    db.session.delete(group)
    db.session.commit()
    log_action('Excluiu Grupo', f'Removeu o grupo {group.name}')
    flash(f'Grupo {group.name} excluído.', 'success')
    return redirect(url_for('index'))

@app.route('/remove_from_group/<int:device_id>', methods=['POST'])
@admin_required
def remove_from_group(device_id):
    device = Device.query.get_or_404(device_id)
    device.group_name = 'Geral'
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/export_csv')
@admin_required
def export_csv():
    from flask import Response
    devices = Device.query.all()
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['ID', 'Hostname', 'IP', 'MAC', 'Fabricante', 'Status', 'Latencia', 'Grupo', 'Ultima Vez Visto'])
    for d in devices:
        status = 'Online' if d.is_online else 'Offline'
        cw.writerow([d.id, d.hostname, d.ip, d.mac, d.vendor, status, d.latency, d.group_name, d.last_seen.strftime('%Y-%m-%d %H:%M:%S')])
    return Response(
        si.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=dispositivos.csv"}
    )

@app.route('/scan_ports/<int:device_id>')
@login_required
def scan_ports(device_id):
    import socket
    device = Device.query.get_or_404(device_id)
    ip = device.ip
    open_ports = []
    common_ports = [21, 22, 23, 25, 53, 80, 110, 135, 139, 143, 443, 445, 3306, 3389, 8080]
    
    for port in common_ports:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.2)
        result = sock.connect_ex((ip, port))
        if result == 0:
            open_ports.append(port)
        sock.close()
        
    return jsonify({"ip": ip, "open_ports": open_ports})

@app.route('/dashboard')
@login_required
def dashboard():
    devices = Device.query.all()
    online_count = sum(1 for d in devices if d.is_online)
    offline_count = len(devices) - online_count
    
    group_counts = {}
    for d in devices:
        group = d.group_name or 'Geral'
        group_counts[group] = group_counts.get(group, 0) + 1
        
    return render_template('dashboard.html', 
                           online_count=online_count, 
                           offline_count=offline_count, 
                           groups=list(group_counts.keys()), 
                           group_counts=list(group_counts.values()))

@app.route('/api/speedtest_stream')
@login_required
def api_speedtest_stream():
    from flask import Response, stream_with_context
    import json
    
    def generate():
        import speedtest
        try:
            yield f"data: {json.dumps({'step': 'init', 'message': 'Buscando melhor servidor...'})}\n\n"
            
            st = speedtest.Speedtest()
            st.get_best_server()
            ping = st.results.ping
            yield f"data: {json.dumps({'step': 'ping', 'ping': round(ping, 2), 'message': 'Testando Download...'})}\n\n"
            
            download = st.download() / 1000000 # Convert to Mbps
            yield f"data: {json.dumps({'step': 'download', 'download': round(download, 2), 'message': 'Testando Upload...'})}\n\n"
            
            upload = st.upload() / 1000000 # Convert to Mbps
            
            # Salva o resultado no banco
            res = SpeedtestResult(download=round(download, 2), upload=round(upload, 2), ping=round(ping, 2))
            db.session.add(res)
            db.session.commit()
            
            yield f"data: {json.dumps({'step': 'done', 'download': round(download, 2), 'upload': round(upload, 2), 'ping': round(ping, 2), 'message': 'Teste Concluído!'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'step': 'error', 'message': str(e)})}\n\n"
            
    return Response(stream_with_context(generate()), mimetype='text/event-stream')

@app.route('/api/speedtest_history')
@login_required
def api_speedtest_history():
    results = SpeedtestResult.query.order_by(SpeedtestResult.timestamp.desc()).limit(10).all()
    results.reverse()
    data = [{
        'time': r.timestamp.strftime('%H:%M'),
        'date': r.timestamp.strftime('%d/%m'),
        'download': r.download,
        'upload': r.upload,
        'ping': r.ping
    } for r in results]
    return jsonify(data)

@app.route('/api/internet_status')
@login_required
def api_internet_status():
    import subprocess, platform
    param = '-n' if platform.system().lower()=='windows' else '-c'
    try:
        # Pings Google DNS to check external internet
        output = subprocess.run(['ping', param, '1', '-w', '1000' if platform.system().lower()=='windows' else '1', '8.8.8.8'], capture_output=True, text=True)
        is_online = output.returncode == 0
        return jsonify({'online': is_online})
    except Exception:
        return jsonify({'online': False})

@app.route('/api/wol/<mac>')
@login_required
def api_wol(mac):
    try:
        import socket
        mac_cleaned = mac.replace(':', '').replace('-', '')
        if len(mac_cleaned) != 12:
            return jsonify({'status': 'error', 'message': 'MAC Inválido'}), 400
        
        data = bytes.fromhex('FF' * 6 + mac_cleaned * 16)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        
        # Envia para múltiplas portas e endereços de broadcast para garantir a entrega (WOL)
        broadcast_addresses = ['255.255.255.255', '<broadcast>']
        for ip in broadcast_addresses:
            for port in [7, 9]:
                try:
                    sock.sendto(data, (ip, port))
                except Exception:
                    pass
        
        sock.close()
        
        system_log('WOL', f'Magic Packet enviado para {mac}.')
        return jsonify({'status': 'success', 'message': f'Magic Packet enviado para {mac}'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/ping_device/<int:device_id>')
@login_required
def api_ping_device(device_id):
    device = Device.query.get_or_404(device_id)
    result = ping_host(device.ip)
    if result:
        device.latency = result.get('latency', device.latency)
        device.is_online = True
        device.last_seen = datetime.now()
        db.session.commit()
        return jsonify({'status': 'success', 'latency': device.latency, 'is_online': True})
    else:
        device.is_online = False
        device.latency = 'N/A'
        db.session.commit()
        return jsonify({'status': 'success', 'latency': 'N/A', 'is_online': False})

@app.route('/api/latencies')
@login_required
def api_latencies():
    devices = Device.query.all()
    return jsonify({str(d.id): (d.latency if d.is_online else 'N/A') for d in devices})

def create_default_config():
    if not AppConfig.query.first():
        db.session.add(AppConfig(
            scan_interval=60, 
            webhook_message="🚨 **Novo Dispositivo Encontrado!**\n**Nome:** {hostname}\n**IP:** {ip}\n**MAC:** {mac}\n**Fabricante:** {vendor}",
            webhook_message_online="✅ **Dispositivo Online!**\n**Nome:** {hostname}\n**IP:** {ip}\n**MAC:** {mac}",
            webhook_message_offline="❌ **Dispositivo Caiu!**\n**Nome:** {hostname}\n**IP:** {ip}\n**MAC:** {mac}"
        ))
        db.session.commit()

def create_default_admin():
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        new_admin = User(username='admin', role='admin')
        new_admin.set_password('admin')
        db.session.add(new_admin)
        db.session.commit()
        print('Usuário admin criado (senha: admin)')

def create_default_group():
    geral = DeviceGroup.query.filter_by(name='Geral').first()
    if not geral:
        db.session.add(DeviceGroup(name='Geral'))
        db.session.commit()

if __name__ == '__main__':
    is_frozen = getattr(sys, 'frozen', False)
    
    with app.app_context():
        db.create_all()
        create_default_admin()
        create_default_config()
        create_default_group()
        config = AppConfig.query.first()
        port = config.app_port if config and hasattr(config, 'app_port') and config.app_port else 2305
    
    if is_frozen:
        # Modo executável: sem debug, abre navegador automaticamente
        threading.Thread(target=background_scanner, daemon=True).start()
        print(f'\n  Netwatch rodando em http://localhost:{port}')
        print(f'  Acesso na rede: http://0.0.0.0:{port}')
        print(f'  Pressione Ctrl+C para encerrar\n')
        webbrowser.open(f'http://localhost:{port}')
        app.run(debug=False, host='0.0.0.0', port=port)
    else:
        # Modo desenvolvimento
        if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
            threading.Thread(target=background_scanner, daemon=True).start()
        # Host 0.0.0.0 permite acesso local e de outros PCs na rede
        app.run(debug=True, host='0.0.0.0', port=port)
