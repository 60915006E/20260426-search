import sqlite3
conn = sqlite3.connect('local_system.db')
cursor = conn.cursor()
cursor.execute("SELECT SYS_NO, TITLE, AUTHOR FROM GLOBAL_SEARCH_INDEX WHERE AUTHOR LIKE '%張三%'")
for row in cursor.fetchall():
    print(row)
