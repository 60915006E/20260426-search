import sqlite3
conn = sqlite3.connect('local_system.db')
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS SAVED_SEARCHES (
    USER_ID TEXT,
    SEARCH_NAME TEXT,
    CONDITIONS_JSON TEXT,
    CREATED_AT DATETIME DEFAULT CURRENT_TIMESTAMP
)''')
conn.commit()
conn.close()
