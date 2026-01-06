import pymysql
from pymysql.cursors import DictCursor
from config import DB_HOST, DB_USER, DB_PASS, DB_NAME, DB_PORT

def get_conn():
    return pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        port=DB_PORT,
        cursorclass=DictCursor,
        autocommit=True
    )

def query(sql, params=None, many=False):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            if params is None:
                cur.execute(sql)
            else:
                if many:
                    cur.executemany(sql, params)
                else:
                    cur.execute(sql, params)
            if sql.strip().lower().startswith(("select", "show")):
                return cur.fetchall()
            return cur.lastrowid
    finally:
        conn.close()
