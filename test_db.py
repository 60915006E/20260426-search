import sqlite3
from app.db_manager import get_system_db_conn, get_data_db_conn

def test():
    sys_conn = get_system_db_conn()
    if isinstance(sys_conn, sqlite3.Connection):
        cur = sys_conn.cursor()
        print("--- SYSTEM_DB TABLES ---")
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        for t in cur.fetchall():
            print(t[0])
            cur.execute(f"PRAGMA table_info({t[0]})")
            print("  ", [c[1] for c in cur.fetchall()])

    data_conn = get_data_db_conn()
    if isinstance(data_conn, sqlite3.Connection):
        cur = data_conn.cursor()
        print("\n--- DATA_DB TABLES ---")
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        for t in cur.fetchall():
            if t[0] in ['VI_IRLIB_REPORT_MAIN', 'VI_IRLIB_FILE']:
                print(t[0])
                cur.execute(f"PRAGMA table_info({t[0]})")
                print("  ", [c[1] for c in cur.fetchall()])

test()
