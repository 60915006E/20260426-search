import oracledb
import sqlite3
import os
from config import Config

# ==============================================================================
# Oracle / SQLite 資料庫連線與 SQL 建構模組 (搜尋測試模組專用)
# ==============================================================================
# Task03: DATA_DB_MODE = 'SQLITE' 時連線至 local_data_test.db
# Task04: 分表架構，各資料類型查詢對應獨立資料表，最後 UNION ALL 合併
# Task05: 各資料表對應基礎搜尋欄位已全部列出，若需新增請於 TABLE_SEARCH_FIELDS 修改
# Task06: 進階搜尋支援 8 種類型，欄位對應定義於 ADVANCED_CATEGORY_FIELDS
# ==============================================================================

# ── 模擬連線參數 (正式上線前請修改為正確 IP、PORT、ServiceName) ──────────────
ORACLE_USER = "system"
ORACLE_PASSWORD = "password123"
ORACLE_DSN = "127.0.0.1:1521/XEPDB1"


# ==============================================================================
# Task05 ── 基礎搜尋欄位設定 (per-table keyword LIKE 比對欄位清單)
# Key   = 資料類型名稱（與 UI 勾選值一致）
# Value = dict:
#   'main_table' : 主表名稱 (不含 Schema prefix)
#   'fields'     : 直接在主表 LIKE 比對的欄位清單
#   'sub_queries' : [可選] 需以 EXISTS 子查詢比對的一對多子表清單
#                   每項為 {'table': 子表名, 'field': 子表欄位名}
# ★ 若需新增搜尋欄位，請在對應的 'fields' 或 'sub_queries' 內新增 ★
# ==============================================================================
TABLE_SEARCH_FIELDS = {
    '技術報告': {
        'main_table': 'VI_IRLIB_REPORT_MAIN',
        'fields': [
            'OVN_RP_NAME',               # 標題
            'OVN_RP_AUTHOR_LIST',         # 作者清單
            'OVN_RP_MAIN_AUTHOR',         # 主要作者
            'OVC_RP_NO',                  # 系統號
            'OVC_RP_CSI_NAME',            # 報告號碼
            'OVN_SUMMARY',                # 摘要
            'OVC_HOST_NAME',              # 執行單位
            'OVC_YEAR',                   # 年度
            'OVC_SECRET_LV_NAME',         # 機密等級名稱
            'OVC_SECRET_ATTRIBUTE',       # 機密屬性
            'OVC_TRADE_SECRET_NAME',      # 工業機密名稱
            'OVC_PROMOTE_CSI_NAME',       # 推廣計畫
            'OVC_TRAIN_NAME',             # 訓練名稱
            'OVN_DESCRIPTION',            # 技術描述
            'OVN_APPLICATION',            # 應用說明
        ],
        # 一對多子表：以 EXISTS 子查詢比對
        'sub_queries': [
            {'table': 'VI_IRLIB_RP_LIB_TITLE',   'field': 'OVC_RP_LIB_TITLE'},     # 圖書館標題
            {'table': 'VI_IRLIB_RP_OTHER_TITLE',  'field': 'OVC_RP_OTHER_TITLE'},    # 其他標題
            {'table': 'VI_IRLIB_RP_OTHER_NAME',   'field': 'OVN_RP_OTHER_NAME'},     # 其他名稱
            {'table': 'VI_IRLIB_RP_KEYWORD',      'field': 'OVN_RP_KEYWORD'},        # 關鍵字
            {'table': 'VI_IRLIB_RP_PLAN',         'field': 'OVN_RP_PLAN_NAME'},      # 計畫名稱
            {'table': 'VI_IRLIB_RP_PLAN',         'field': 'OVC_RP_PLAN_CDE'},       # 計畫代碼
        ],
        # UNION ALL 時輸出的統一欄位對應 (統一別名)
        'select_cols': {
            'SYS_NO':       'OVC_RP_NO',
            'TITLE':        'OVN_RP_NAME',
            'AUTHOR':       'OVN_RP_AUTHOR_LIST',
            'SUMMARY':      'OVN_SUMMARY',
            'YEAR':         'OVC_YEAR',
            'DEPT_NAME':    'OVC_HOST_NAME',
            'SECRET_LV':    'OVC_SECRET_LV_CDE',
        },
        'public_field':     'OVC_PUBLIC_TYPE_CDE',   # 公開過濾欄位
    },
    '史政': {
        'main_table': 'VI_IRLIB_HISTORY_MAIN',
        'fields': [
            'OVN_HS_NAME',            # 史政標題
            'OVC_RP_NO',              # 系統號
            'OVC_HS_SUMMARY',         # 摘要
            'OVN_HA_BELONG',          # 所屬單位
            'OVC_HS_PULISH_YEAE',     # 出版年度 (欄位名稱依資料庫原始定義，含錯字)
            'OVC_GET_YEAR',           # 取得年度
        ],
        'sub_queries': [],            # 史政無一對多子表
        'select_cols': {
            'SYS_NO':       'OVC_RP_NO',
            'TITLE':        'OVN_HS_NAME',
            'AUTHOR':       "''",      # 史政無作者欄位，以空字串補位
            'SUMMARY':      'OVC_HS_SUMMARY',
            'YEAR':         'OVC_HS_PULISH_YEAE',
            'DEPT_NAME':    'OVN_HA_BELONG',
            'SECRET_LV':    "''",
        },
        'public_field':     'OVC_PUBLIC_TYPE_CDE',
    },
    '史政照片': {
        'main_table': 'VI_IRLIB_PHOTO_MAIN',
        'fields': [
            'OVN_TO_NAME',                # 照片標題
            'OVC_RP_NO',                  # 系統號
            'OVN_TO_PEOPLE',              # 相關人員
            'OVN_TO_SUMMARY',             # 摘要
            'OVC_TO_APPLY_DEPT1_NAME',    # 申請單位1
            'OVC_TO_APPLY_DEPT2_NAME',    # 申請單位2
            'ODT_TO_DATE',                # 照片日期
        ],
        'sub_queries': [],
        'select_cols': {
            'SYS_NO':       'OVC_RP_NO',
            'TITLE':        'OVN_TO_NAME',
            'AUTHOR':       'OVN_TO_PEOPLE',
            'SUMMARY':      'OVN_TO_SUMMARY',
            'YEAR':         'ODT_TO_DATE',
            'DEPT_NAME':    'OVC_TO_APPLY_DEPT1_NAME',
            'SECRET_LV':    "''",
        },
        'public_field':     'OVC_PUBLIC_TYPE_CDE',
    },
    '逸光報': {
        'main_table': 'VI_IRLIB_PAPER_MAIN',
        'fields': [
            'OVN_FILE_NAME',      # 逸光報標題
            'OVC_RP_NO',          # 系統號
            'OVN_FLD_DESC',       # 內容描述
            'ODT_PRI_DATE',       # 發行日期
        ],
        'sub_queries': [],
        'select_cols': {
            'SYS_NO':       'OVC_RP_NO',
            'TITLE':        'OVN_FILE_NAME',
            'AUTHOR':       "''",
            'SUMMARY':      'OVN_FLD_DESC',
            'YEAR':         'ODT_PRI_DATE',
            'DEPT_NAME':    "''",
            'SECRET_LV':    "''",
        },
        'public_field':     'OVC_PUBLIC_TYPE_CDE',
    },
}


# ==============================================================================
# Task06 ── 進階搜尋欄位類型對應 (8 種類型 → 各資料類型的欄位清單)
# Key   = 使用者介面的分類名稱
# Value = dict: {資料類型 → [欄位清單]}
# ★ 若需新增進階搜尋類型或欄位，請在此處修改 ★
# ==============================================================================
ADVANCED_CATEGORY_FIELDS = {
    '標題': {
        '技術報告':  ['OVN_RP_NAME'],
        '史政':      ['OVN_HS_NAME'],
        '史政照片':  ['OVN_TO_NAME'],
        '逸光報':    ['OVN_FILE_NAME'],
    },
    '作者': {
        '技術報告':  ['OVN_RP_AUTHOR_LIST', 'OVN_RP_MAIN_AUTHOR'],
        '史政':      [],
        '史政照片':  ['OVN_TO_PEOPLE'],
        '逸光報':    [],
    },
    '報告系統唯一編號': {
        '技術報告':  ['OVC_RP_NO'],
        '史政':      ['OVC_RP_NO'],
        '史政照片':  ['OVC_RP_NO'],
        '逸光報':    ['OVC_RP_NO'],
    },
    '報告號碼': {
        '技術報告':  ['OVC_RP_CSI_NAME'],
        '史政':      [],
        '史政照片':  [],
        '逸光報':    [],
    },
    '內容': {
        '技術報告':  ['OVN_SUMMARY'],
        '史政':      ['OVC_HS_SUMMARY'],
        '史政照片':  ['OVN_TO_SUMMARY'],
        '逸光報':    ['OVN_FLD_DESC'],
    },
    '單位': {
        '技術報告':  ['OVC_HOST_NAME'],
        '史政':      ['OVN_HA_BELONG'],
        '史政照片':  ['OVC_TO_APPLY_DEPT1_NAME', 'OVC_TO_APPLY_DEPT2_NAME'],
        '逸光報':    [],
    },
    '年度': {
        '技術報告':  ['OVC_YEAR'],
        '史政':      ['OVC_HS_PULISH_YEAE', 'OVC_GET_YEAR'],
        '史政照片':  ['ODT_TO_DATE'],
        '逸光報':    ['ODT_PRI_DATE'],
    },
    '機密等級': {
        '技術報告':  ['OVC_SECRET_LV_NAME', 'OVC_SECRET_ATTRIBUTE', 'OVC_TRADE_SECRET_NAME'],
        '史政':      [],
        '史政照片':  [],
        '逸光報':    [],
    },
    '類型': {
        '技術報告':  ['OVC_RP_CAT_NAME'],
        '史政':      ['OVC_HS_CAT_NAME'],
        '史政照片':  [],
        '逸光報':    [],
    },
}

# 允許的資料類型白名單（防止使用者偽造 data_type 參數）
ALLOWED_DATA_TYPES = ['技術報告', '史政', '史政照片', '逸光報']


def get_oracle_conn():
    """
    取得資料庫連線，依據 DATA_DB_MODE 切換 SQLite 或 Oracle。
    Task03: 模式 A (SQLITE) 連線至 local_data_test.db
    """
    mode = getattr(Config, 'DATA_DB_MODE', 'ORACLE')

    if mode == 'SQLITE':
        try:
            db_path = getattr(Config, 'DATA_DB_URI', 'local_data_test.db')
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            return conn
        except Exception as e:
            raise ConnectionError(f"SQLite 資料庫連線失敗: {str(e)}")
    else:
        try:
            conn = oracledb.connect(
                user=ORACLE_USER,
                password=ORACLE_PASSWORD,
                dsn=ORACLE_DSN,
            )
            conn.autocommit = False
            return conn
        except Exception as e:
            raise ConnectionError(f"Oracle 資料庫連線失敗: {str(e)}")


def execute_query(sql, parameters=None):
    """
    執行 SELECT 查詢的公用方法。
    支援 SQLite (positional :1/:2) 與 Oracle (:name) 兩種繫結變數格式。
    """
    if parameters is None:
        parameters = {}

    conn = get_oracle_conn()
    cursor = conn.cursor()

    try:
        cursor.execute(sql, parameters)
        columns = [d[0] for d in cursor.description] if cursor.description else []

        if isinstance(conn, sqlite3.Connection):
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        else:
            def rowfactory(*args):
                return dict(zip(columns, args))
            cursor.rowfactory = rowfactory
            results = cursor.fetchall()

        return results
    except Exception as e:
        raise e
    finally:
        cursor.close()
        conn.close()


def _build_one_type_block(data_type, prefix, keyword, advanced_filters, param_dict, param_counter):
    """
    為單一資料類型建立 SELECT 子句（用於後續 UNION ALL 合併）。

    Args:
        data_type        : 資料類型名稱（'技術報告' 等）
        prefix           : Schema 首碼（'IRLIB.' 或 ''）
        keyword          : 基礎關鍵字
        advanced_filters : 進階搜尋條件清單 [{'category', 'operator', 'value'}]
        param_dict       : 共用的繫結參數字典（會被修改）
        param_counter    : [int] mutable wrapper，用於追蹤目前參數編號

    Returns:
        sql_block (str) : 此資料類型的完整 SELECT 子句字串（含 WHERE），
                          若無任何條件且不在目標類型則回傳 None
    """
    cfg = TABLE_SEARCH_FIELDS.get(data_type)
    if not cfg:
        return None

    main_table = prefix + cfg['main_table']
    cols = cfg['select_cols']
    pub_field = cfg['public_field']

    # ── SELECT 欄位對應（統一別名，供 UNION ALL 合併後使用）──────────────────
    def col_expr(alias):
        raw = cols.get(alias, "''")
        # 若為字面空字串，直接輸出
        if raw == "''":
            return f"'' AS {alias}"
        return f"{raw} AS {alias}"

    select_clause = ", ".join([
        col_expr('SYS_NO'),
        col_expr('TITLE'),
        col_expr('AUTHOR'),
        col_expr('SUMMARY'),
        col_expr('YEAR'),
        col_expr('DEPT_NAME'),
        col_expr('SECRET_LV'),
        f"'{data_type}' AS DATA_TYPE",
    ])

    # ── WHERE 子句建構 ────────────────────────────────────────────────────────
    # 資安鐵律：第一個條件永遠必須是 OVC_PUBLIC_TYPE_CDE = 'Y'
    where_parts = [f"{pub_field} = 'Y'"]

    # ── 基礎關鍵字：對主表欄位做 OR LIKE ──
    if keyword:
        kw_conditions = []

        # 主表直接欄位
        for field in cfg['fields']:
            pk = f"kw_{data_type}_{field}_{param_counter[0]}"
            param_dict[pk] = f"%{keyword}%"
            kw_conditions.append(f"{field} LIKE :{pk}")
            param_counter[0] += 1

        # 一對多子表：EXISTS 子查詢
        for sub in cfg['sub_queries']:
            sub_table = prefix + sub['table']
            sub_field = sub['field']
            pk = f"kw_{data_type}_{sub_field}_{param_counter[0]}"
            param_dict[pk] = f"%{keyword}%"
            exists_sql = (
                f"EXISTS (SELECT 1 FROM {sub_table} S "
                f"WHERE S.OVC_RP_NO = M.OVC_RP_NO AND S.{sub_field} LIKE :{pk})"
            )
            kw_conditions.append(exists_sql)
            param_counter[0] += 1

        if kw_conditions:
            where_parts.append("(" + " OR ".join(kw_conditions) + ")")

    # ── 進階搜尋條件 ──
    if advanced_filters:
        adv_parts = []
        for i, f in enumerate(advanced_filters):
            category = f.get('category', '')
            op = f.get('operator', 'AND').upper()
            val = f.get('value', '').strip()
            if not val:
                continue

            # 取得此類型對應的欄位清單
            cat_fields = ADVANCED_CATEGORY_FIELDS.get(category, {}).get(data_type, [])
            if not cat_fields:
                continue  # 此資料類型無此分類欄位，跳過

            field_conds = []
            for field in cat_fields:
                pk = f"adv_{data_type}_{category}_{field}_{param_counter[0]}"
                param_dict[pk] = f"%{val}%"
                field_conds.append(f"{field} LIKE :{pk}")
                param_counter[0] += 1

            if not field_conds:
                continue

            cond_expr = "(" + " OR ".join(field_conds) + ")"

            if op == 'OR':
                logical_op = "OR"
            elif op in ('AND NOT', 'NOR'):
                logical_op = "AND NOT"
            else:
                logical_op = "AND"

            if adv_parts:
                adv_parts.append(f"{logical_op} {cond_expr}")
            else:
                adv_parts.append(cond_expr)

        if adv_parts:
            where_parts.append("(" + " ".join(adv_parts) + ")")

    where_clause = " AND ".join(where_parts)

    sql_block = (
        f"SELECT {select_clause} "
        f"FROM {main_table} M "
        f"WHERE {where_clause}"
    )
    return sql_block


def build_search_sql(keyword, advanced_filters=None, data_types=None):
    """
    Task04: 分表架構主要入口。
    依使用者勾選的 data_types 對各對應資料表各別建立 SELECT，再以 UNION ALL 合併。

    **資安鐵律**: 每張資料表的 WHERE 第一條件永遠必須包含 OVC_PUBLIC_TYPE_CDE = 'Y'。

    Args:
        keyword          (str)  : 基礎關鍵字搜尋輸入（空字串則不加關鍵字條件）
        advanced_filters (list) : 進階搜尋條件清單
                                  [{'category': '標題', 'operator': 'AND', 'value': 'AI'}, ...]
                                  ★ 注意：此處 key 改為 'category'（對應 Task06 的 8 種類型）
        data_types       (list) : 使用者勾選的資料類型清單；None 或空值 = 全部類型

    Returns:
        tuple (sql, param_dict)  : 組合完成的 SQL 與對應的繫結參數字典
    """
    prefix = getattr(Config, 'DATA_DB_SCHEMA', '') if hasattr(Config, 'DATA_DB_SCHEMA') else ''

    # 若未指定類型，預設查詢全部
    if not data_types:
        target_types = ALLOWED_DATA_TYPES
    else:
        # 白名單過濾，防止偽造
        target_types = [t for t in data_types if t in ALLOWED_DATA_TYPES]

    if not target_types:
        # 若全部被過濾掉，回傳空結果 SQL
        return "SELECT '' AS SYS_NO, '' AS TITLE, '' AS AUTHOR, '' AS SUMMARY, '' AS YEAR, '' AS DEPT_NAME, '' AS SECRET_LV, '' AS DATA_TYPE WHERE 1=0", {}

    param_dict = {}
    param_counter = [0]   # 使用 list 讓子函式可以修改同一個計數器

    blocks = []
    for dt in target_types:
        block = _build_one_type_block(
            data_type=dt,
            prefix=prefix,
            keyword=keyword,
            advanced_filters=advanced_filters or [],
            param_dict=param_dict,
            param_counter=param_counter,
        )
        if block:
            blocks.append(block)

    if not blocks:
        return "SELECT '' AS SYS_NO, '' AS TITLE, '' AS AUTHOR, '' AS SUMMARY, '' AS YEAR, '' AS DEPT_NAME, '' AS SECRET_LV, '' AS DATA_TYPE WHERE 1=0", {}

    # UNION ALL 合併所有資料類型的結果
    combined_sql = "\nUNION ALL\n".join(blocks)

    # 包裝成外層 SELECT 以便後續分頁與排序
    final_sql = f"SELECT * FROM (\n{combined_sql}\n) COMBINED_RESULT ORDER BY DATA_TYPE, SYS_NO DESC"

    return final_sql, param_dict
