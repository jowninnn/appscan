import sqlite3

try:
    conn = sqlite3.connect('network_monitor.db')
    cursor = conn.cursor()
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS speedtest_result (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        download FLOAT,
        upload FLOAT,
        ping FLOAT
    )
    ''')
    conn.commit()
    print("Table created")
except Exception as e:
    print(e)
finally:
    conn.close()
