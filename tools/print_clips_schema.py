import sqlite3

conn = sqlite3.connect('factory.db')
c = conn.cursor()
c.execute("PRAGMA table_info(clips)")
for col in c.fetchall():
    print(col)

c.execute("SELECT * FROM clips WHERE status = 'edited' LIMIT 1")
row = c.fetchone()
print("\nSample edited row:")
print(row)
