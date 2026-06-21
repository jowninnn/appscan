import sqlite3

try:
    conn = sqlite3.connect('network_monitor.db')
    cursor = conn.cursor()
    cursor.execute("ALTER TABLE app_config ADD COLUMN webhook_url VARCHAR(255);")
    cursor.execute("ALTER TABLE device ADD COLUMN latency VARCHAR(20) DEFAULT 'N/A';")
    conn.commit()
    print("DB Updated")
except Exception as e:
    print(e)
finally:
    conn.close()
