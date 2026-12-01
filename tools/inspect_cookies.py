import sqlite3
import os

db = os.path.expandvars(r"%TEMP%\chrome_cookies_test")
conn = sqlite3.connect(db)
c = conn.cursor()
c.execute("SELECT host_key, name, length(encrypted_value), hex(substr(encrypted_value, 1, 3)) FROM cookies WHERE host_key LIKE '%youtube%' LIMIT 10")
rows = c.fetchall()
print(f"Found {len(rows)} youtube cookies:")
for r in rows:
    print(r)
