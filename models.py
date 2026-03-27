from database import db
from datetime import datetime

class Device(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mac = db.Column(db.String(17), unique=True, nullable=False)
    ip = db.Column(db.String(15), nullable=False)
    hostname = db.Column(db.String(100), nullable=True)  # Nome dado pelo usuario
    vendor = db.Column(db.String(100), nullable=True)    # Fabricante (opcional, futuro)
    last_seen = db.Column(db.DateTime, default=datetime.now)
    is_online = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'mac': self.mac,
            'ip': self.ip,
            'hostname': self.hostname or 'Desconhecido',
            'last_seen': self.last_seen.strftime('%Y-%m-%d %H:%M:%S'),
            'is_online': self.is_online
        }
