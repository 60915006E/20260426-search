import sqlite3
conn = sqlite3.connect('local_system.db')
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(GLOBAL_SEARCH_INDEX)")
for row in cursor.fetchall():
    print(row)
