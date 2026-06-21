import sqlite3

try:
    conn = sqlite3.connect('network_monitor.db')
    cursor = conn.cursor()
    cursor.execute("ALTER TABLE user ADD COLUMN theme VARCHAR(20) DEFAULT 'dark';")
    cursor.execute("ALTER TABLE user ADD COLUMN sound_muted BOOLEAN DEFAULT 0;")
    cursor.execute("ALTER TABLE user ADD COLUMN sound_volume INTEGER DEFAULT 30;")
    conn.commit()
    print("DB Updated")
except Exception as e:
    print(e)
finally:
    conn.close()
