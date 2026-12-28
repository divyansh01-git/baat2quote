import sqlite3

DATABASE_NAME = "baat2quote.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE_NAME)

    connection.row_factory = sqlite3.Row

    return connection


def create_tables():
    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS quotations (
            quotation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_category TEXT NOT NULL,
            trade TEXT NOT NULL,
            total_amount REAL NOT NULL,
            quotation_status TEXT NOT NULL,
            approval_status TEXT NOT NULL,
            location TEXT,
            created_at TEXT NOT NULL,
            sheets_sync_status TEXT NOT NULL DEFAULT 'synced'
        )
    """)
    columns = connection.execute(
        "PRAGMA table_info(quotations)"
    ).fetchall()

    column_names = [column["name"] for column in columns]

    if "sheets_sync_status" not in column_names:
        connection.execute("""
            ALTER TABLE quotations
            ADD COLUMN sheets_sync_status TEXT NOT NULL DEFAULT 'synced'
        """)

    connection.commit()
    connection.close()

def save_quotation(quotation):
    connection = get_db_connection()

    cursor = connection.execute("""
        INSERT INTO quotations (
            service_category,
            trade,
            total_amount,
            quotation_status,
            approval_status,
            location,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        quotation["service_category"],
        quotation["trade"],
        quotation["total_amount"],
        quotation["quotation_status"],
        quotation["approval_status"],
        quotation.get("location"),
        quotation["created_at"]
    ))

    connection.commit()

    quotation_id = cursor.lastrowid

    connection.close()

    return quotation_id

def get_all_quotations():
    connection = get_db_connection()

    rows = connection.execute("""
        SELECT * FROM quotations
        ORDER BY quotation_id
    """).fetchall()

    connection.close()

    return [dict(row) for row in rows]

def get_quotation_by_id(quotation_id):
    connection = get_db_connection()

    row = connection.execute("""
        SELECT * FROM quotations
        WHERE quotation_id = ?
    """, (quotation_id,)).fetchone()

    connection.close()

    if row is None:
        return None

    return dict(row)

def update_quotation_status(quotation_id, approval_status):
    connection = get_db_connection()

    cursor = connection.execute("""
        UPDATE quotations
        SET approval_status = ?
        WHERE quotation_id = ?
    """, (approval_status, quotation_id))

    connection.commit()

    updated = cursor.rowcount > 0

    connection.close()

    return updated

def update_sheets_sync_status(quotation_id, sync_status):
    connection = get_db_connection()

    cursor = connection.execute("""
        UPDATE quotations
        SET sheets_sync_status = ?
        WHERE quotation_id = ?
    """, (sync_status, quotation_id))

    connection.commit()

    updated = cursor.rowcount > 0

    connection.close()

    return updated

def get_failed_sync_quotations():
    connection = get_db_connection()

    rows = connection.execute("""
        SELECT * FROM quotations
        WHERE sheets_sync_status = 'failed'
        ORDER BY quotation_id
    """).fetchall()

    connection.close()

    return [dict(row) for row in rows]

if __name__ == "__main__":
    create_tables()
    print("Database tables initialised successfully.")