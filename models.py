from database import db
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

class AppConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    scan_interval = db.Column(db.Integer, default=60)
    webhook_url = db.Column(db.String(255), nullable=True)
    webhook_message = db.Column(db.Text, nullable=True)
    webhook_message_online = db.Column(db.Text, nullable=True)
    webhook_message_offline = db.Column(db.Text, nullable=True)
    app_port = db.Column(db.Integer, default=2305)
    
class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.now)
    username = db.Column(db.String(50), nullable=False)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text, nullable=True)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='normal') 
    recovery_code = db.Column(db.String(10), nullable=True)
    theme = db.Column(db.String(20), default='dark')
    sound_muted = db.Column(db.Boolean, default=False)
    sound_volume = db.Column(db.Integer, default=30)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class DeviceGroup(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

class Device(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mac = db.Column(db.String(17), unique=True, nullable=True)
    ip = db.Column(db.String(15), nullable=False)
    hostname = db.Column(db.String(100), nullable=True)  # Nome dado pelo usuario
    vendor = db.Column(db.String(100), nullable=True)    # Fabricante (opcional, futuro)
    last_seen = db.Column(db.DateTime, default=datetime.now)
    is_online = db.Column(db.Boolean, default=True)
    group_name = db.Column(db.String(50), default='Geral')
    latency = db.Column(db.String(20), default='N/A')
    icon = db.Column(db.String(50), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'mac': self.mac,
            'ip': self.ip,
            'hostname': self.hostname or 'Desconhecido',
            'last_seen': self.last_seen.strftime('%Y-%m-%d %H:%M:%S'),
            'is_online': self.is_online,
            'latency': self.latency or 'N/A',
            'vendor': self.vendor or 'Desconhecido'
        }

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.now)
    device_name = db.Column(db.String(100))
    device_ip = db.Column(db.String(15))
    group_name = db.Column(db.String(50))
    status = db.Column(db.String(20)) # 'Online' or 'Offline'

class HiddenLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    log_id = db.Column(db.Integer, nullable=False)

class SpeedtestResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.now)
    download = db.Column(db.Float)
    upload = db.Column(db.Float)
    ping = db.Column(db.Float)

