# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from contextlib import closing

from customer_database import get_connection


# ===================================
# 2. INITIALIZE TELEPHONE HISTORY
# ===================================

def initialize_telephony_history():

    with closing(get_connection()) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS telephony_sessions (
                session_id TEXT PRIMARY KEY,
                direction TEXT NOT NULL
                    CHECK(direction IN ('inbound', 'outbound')),
                source TEXT NOT NULL DEFAULT 'sip',
                started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                ended_at TEXT,
                status TEXT NOT NULL DEFAULT 'active'
            )
        """)

        connection.commit()


# ===================================
# 3. REGISTER TELEPHONE SESSION
# ===================================

def register_telephone_session(session_id, direction):

    if direction not in {"inbound", "outbound"}:

        raise ValueError("Invalid telephone direction.")

    with closing(get_connection()) as connection:

        connection.execute("""
            INSERT OR IGNORE INTO telephony_sessions (
                session_id,
                direction
            )
            VALUES (?, ?)
        """, (session_id, direction))

        connection.commit()


# ===================================
# 4. CLOSE TELEPHONE SESSION
# ===================================

def close_telephone_session(session_id):

    with closing(get_connection()) as connection:

        cursor = connection.execute("""
            UPDATE telephony_sessions
            SET status = 'ended',
                ended_at = CURRENT_TIMESTAMP
            WHERE session_id = ?
            AND status = 'active'
        """, (session_id,))

        connection.commit()

        return cursor.rowcount > 0


# ===================================
# 5. RETRIEVE TELEPHONE HISTORY
# ===================================

def get_telephone_history():

    with closing(get_connection()) as connection:

        connection.row_factory = __import__("sqlite3").Row

        records = connection.execute("""
            SELECT *
            FROM telephony_sessions
            ORDER BY started_at DESC
            LIMIT 100
        """).fetchall()

        return [dict(record) for record in records]


# ===================================
# 6. TELEPHONE ANALYTICS
# ===================================

def get_telephone_analytics():

    with closing(get_connection()) as connection:

        connection.row_factory = __import__("sqlite3").Row

        result = connection.execute("""
            SELECT
                COUNT(*) AS total_calls,

                COALESCE(SUM(
                    direction = 'inbound'
                ), 0) AS inbound_calls,

                COALESCE(SUM(
                    direction = 'outbound'
                ), 0) AS outbound_calls,

                COALESCE(SUM(
                    status = 'active'
                ), 0) AS active_calls,

                COALESCE(SUM(
                    status = 'ended'
                ), 0) AS ended_calls

            FROM telephony_sessions
        """).fetchone()

        return dict(result)


# ===================================
# 7. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    initialize_telephony_history()

    print("Telephone history:")
    print(get_telephone_history())

    print("Telephone analytics:")
    print(get_telephone_analytics())
