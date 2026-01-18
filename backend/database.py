import sqlite3
import os
import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'monitor.db')

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # 创建报警表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            image_path TEXT,
            behaviors TEXT,
            details TEXT
        )
    ''')
    conn.commit()
    conn.close()

def save_alert(image_filename, behaviors, details):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute('''
        INSERT INTO alerts (timestamp, image_path, behaviors, details)
        VALUES (?, ?, ?, ?)
    ''', (timestamp, image_filename, str(behaviors), str(details)))
    conn.commit()
    conn.close()
    print(f"[DB] Saved alert: {timestamp}")

def get_alerts(limit=50, start_date=None, end_date=None):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    query = 'SELECT * FROM alerts'
    params = []
    conditions = []
    
    if start_date:
        conditions.append("timestamp >= ?")
        params.append(start_date)
    
    if end_date:
        # 结束日期通常是指当天的23:59:59，或者第二天0点前
        # 这里假设传入的是 'YYYY-MM-DD'，我们加上时间让其覆盖全天
        conditions.append("timestamp <= ?")
        params.append(end_date + " 23:59:59")
        
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
        
    query += ' ORDER BY id DESC LIMIT ?'
    params.append(limit)
    
    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
