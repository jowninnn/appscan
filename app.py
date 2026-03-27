from flask import Flask, render_template, jsonify, request, redirect, url_for
from database import db
from models import Device
from scanner import scan_network
from datetime import datetime
import os

app = Flask(__name__)

# Configuração do Banco de Dados
db_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'network_monitor.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

@app.route('/')
def index():
    devices = Device.query.order_by(Device.last_seen.desc()).all()
    return render_template('index.html', devices=devices)

@app.route('/scan', methods=['POST'])
def run_scan():
    """Executa o scan e atualiza o banco de dados."""
    found_devices = scan_network()
    
    # Marcamos todos como offline inicialmente? 
    # Estratégia: Update nos que achamos, e verificar os que não achamos.
    # Por simplicidade: Assumimos que o scan é completo.
    # Mas ARP pode falhar. Vamos apenas atualizar 'last_seen' e 'is_online' dos encontrados.
    # E para os não encontrados? Idealmente teríamos que marcar como offline se passou muito tempo.
    
    # Vamos marcar todos como 'talvez offline' antes? Não, melhor marcar os encontrados como online agora.
    
    # Mapa de IPs encontrados para processamento rápido
    found_macs = {d['mac']: d for d in found_devices}
    
    # Atualiza existentes e marca novos
    for device_data in found_devices:
        device = Device.query.filter_by(mac=device_data['mac']).first()
        if device:
            device.ip = device_data['ip'] # IP pode ter mudado
            device.last_seen = datetime.now()
            device.is_online = True
        else:
            new_device = Device(
                mac=device_data['mac'],
                ip=device_data['ip'],
                hostname='Novo Dispositivo',
                is_online=True
            )
            db.session.add(new_device)
    
    # Opcional: Marcar como offline dispositivos não vistos neste scan
    # Risco: host firewall bloqueando ARP momentanemente.
    # Vamos implementar uma lógica simples: se não visto agora, marca offline.
    all_devices = Device.query.all()
    for dev in all_devices:
        if dev.mac not in found_macs:
            dev.is_online = False
    
    db.session.commit()
    return jsonify({'status': 'success', 'count': len(found_devices)})

@app.route('/update_device/<int:device_id>', methods=['POST'])
def update_device(device_id):
    device = Device.query.get_or_404(device_id)
    new_name = request.form.get('hostname')
    if new_name:
        device.hostname = new_name
        db.session.commit()
    return redirect(url_for('index'))

@app.route('/delete_device/<int:device_id>', methods=['POST'])
def delete_device(device_id):
    device = Device.query.get_or_404(device_id)
    db.session.delete(device)
    db.session.commit()
    return redirect(url_for('index'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    # Host 0.0.0.0 permite acesso local e de outros PCs na rede
    app.run(debug=True, host='0.0.0.0', port=2305)
