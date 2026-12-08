# ===================================
# 1. IMPORT LIBRARIES
# ===================================

from contextlib import closing

from customer_database import get_connection


# ===================================
# 2. INITIALIZE DATABASE TABLES
# ===================================

def initialize_history_database():

    with closing(get_connection()) as connection:

        connection.executescript("""

            CREATE TABLE IF NOT EXISTS call_sessions (

                session_id TEXT PRIMARY KEY,

                started_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                ended_at TEXT,

                status TEXT NOT NULL DEFAULT 'active',

                summary TEXT,

                CHECK (status IN ('active', 'ended'))

            );

            CREATE TABLE IF NOT EXISTS conversation_turns (

                turn_id INTEGER PRIMARY KEY AUTOINCREMENT,

                session_id TEXT NOT NULL,

                customer_message TEXT,

                agent_response TEXT,

                intent TEXT NOT NULL,

                latency REAL,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (session_id)
                    REFERENCES call_sessions(session_id)

            );

            CREATE INDEX IF NOT EXISTS idx_turn_session

                ON conversation_turns(session_id);

        """)

        connection.commit()

    print("[DATABASE] Call history tables ready.")


# ===================================
# 3. PROTECT SENSITIVE INFORMATION
# ===================================

def prepare_history_text(message, response, intent):

    # Avoid storing raw OTPs, email addresses,
    # phone numbers and personal information.
    #
    # For this PoC, persist interaction metadata
    # rather than unrestricted conversation text.

    return (

        "[Customer message withheld]",

        f"Agent handled intent: {intent}"

    )


# ===================================
# 4. SAVE CONVERSATION TURN
# ===================================

def save_conversation_turn(
    session_id,
    message,
    response,
    intent,
    latency,
    end_call=False
):

    safe_message, safe_response = prepare_history_text(

        message,
        response,
        intent

    )

    with closing(get_connection()) as connection:

        # Create session if it does not exist.

        connection.execute("""

            INSERT OR IGNORE INTO call_sessions
            (session_id)

            VALUES (?)

        """, (session_id,))

        # Do not append new turns to ended sessions.

        session = connection.execute("""

            SELECT status
            FROM call_sessions
            WHERE session_id = ?

        """, (session_id,)).fetchone()

        if session["status"] == "ended":

            return False

        # Store the conversation turn.

        connection.execute("""

            INSERT INTO conversation_turns (

                session_id,
                customer_message,
                agent_response,
                intent,
                latency

            )

            VALUES (?, ?, ?, ?, ?)

        """, (

            session_id,

            safe_message,

            safe_response,

            intent,

            latency

        ))

        connection.commit()

    # Automatically close completed conversations.

    if end_call:

        close_call_session(session_id)

    return True


# ===================================
# 5. GENERATE AUTOMATIC CALL SUMMARY
# ===================================

def generate_call_summary(session_id):

    with closing(get_connection()) as connection:

        rows = connection.execute("""

            SELECT

                intent,

                COUNT(*) AS count

            FROM conversation_turns

            WHERE session_id = ?

            GROUP BY intent

            ORDER BY MIN(turn_id)

        """, (session_id,)).fetchall()

    if not rows:

        return "No conversation turns recorded."

    total_turns = sum(
        row["count"] for row in rows
    )

    intent_summary = ", ".join(

        f"{row['intent'].replace('_', ' ')} "
        f"({row['count']} turns)"

        for row in rows

    )

    return (

        f"The conversation contained {total_turns} turns. "

        f"Topics and workflows handled: {intent_summary}."

    )


# ===================================
# 6. CLOSE CALL SESSION
# ===================================

def close_call_session(session_id):

    summary = generate_call_summary(session_id)

    with closing(get_connection()) as connection:

        result = connection.execute("""

            UPDATE call_sessions

            SET ended_at = CURRENT_TIMESTAMP,

                status = 'ended',

                summary = ?

            WHERE session_id = ?

            AND status = 'active'

        """, (

            summary,
            session_id

        ))

        connection.commit()

        return result.rowcount > 0


# ===================================
# 7. RETRIEVE CALL HISTORY
# ===================================

def get_call_history():

    with closing(get_connection()) as connection:

        rows = connection.execute("""

            SELECT

                session_id,

                started_at,

                ended_at,

                status,

                summary,

                CASE

                    WHEN ended_at IS NOT NULL

                    THEN ROUND(

                        (
                            julianday(ended_at)
                            - julianday(started_at)
                        ) * 86400,

                        2

                    )

                    ELSE NULL

                END AS duration_seconds

            FROM call_sessions

            ORDER BY started_at DESC

            LIMIT 100

        """).fetchall()

    return [dict(row) for row in rows]


# ===================================
# 8. RETRIEVE INDIVIDUAL CALL
# ===================================

def get_call(session_id):

    with closing(get_connection()) as connection:

        row = connection.execute("""

            SELECT *

            FROM call_sessions

            WHERE session_id = ?

        """, (session_id,)).fetchone()

    return dict(row) if row else None


# ===================================
# 9. RETRIEVE CONVERSATION HISTORY
# ===================================

def get_conversation_history(session_id):

    with closing(get_connection()) as connection:

        rows = connection.execute("""

            SELECT *

            FROM conversation_turns

            WHERE session_id = ?

            ORDER BY turn_id

        """, (session_id,)).fetchall()

    return [dict(row) for row in rows]


# ===================================
# 10. GENERATE DASHBOARD ANALYTICS
# ===================================

def get_analytics():

    with closing(get_connection()) as connection:

        # -----------------------------------
        # SESSION METRICS
        # -----------------------------------

        sessions = connection.execute("""

            SELECT

                COUNT(*) AS total_sessions,

                SUM(

                    CASE WHEN status = 'active'
                    THEN 1 ELSE 0 END

                ) AS active_sessions,

                SUM(

                    CASE WHEN status = 'ended'
                    THEN 1 ELSE 0 END

                ) AS ended_sessions,

                AVG(

                    CASE WHEN ended_at IS NOT NULL

                    THEN (

                        julianday(ended_at)
                        - julianday(started_at)

                    ) * 86400

                    END

                ) AS average_session_duration

            FROM call_sessions

        """).fetchone()

        # -----------------------------------
        # CONVERSATION METRICS
        # -----------------------------------

        turns = connection.execute("""

            SELECT

                COUNT(*) AS total_turns,

                AVG(latency) AS average_latency,

                MIN(latency) AS minimum_latency,

                MAX(latency) AS maximum_latency

            FROM conversation_turns

        """).fetchone()

        # -----------------------------------
        # INTENT DISTRIBUTION
        # -----------------------------------

        intents = connection.execute("""

            SELECT

                intent,

                COUNT(*) AS count

            FROM conversation_turns

            GROUP BY intent

            ORDER BY count DESC

        """).fetchall()

    return {

        "total_sessions":
            sessions["total_sessions"] or 0,

        "active_sessions":
            sessions["active_sessions"] or 0,

        "ended_sessions":
            sessions["ended_sessions"] or 0,

        "average_session_duration":

            round(
                sessions["average_session_duration"] or 0,
                2
            ),

        "total_turns":
            turns["total_turns"] or 0,

        "average_latency":
            round(turns["average_latency"] or 0, 3),

        "minimum_latency":
            round(turns["minimum_latency"] or 0, 3),

        "maximum_latency":
            round(turns["maximum_latency"] or 0, 3),

        "intent_distribution":
            [dict(row) for row in intents]

    }


# ===================================
# 11. INDEPENDENT TESTING
# ===================================

if __name__ == "__main__":

    import json

    initialize_history_database()

    print("\nCALL HISTORY")

    print("=" * 50)

    print(
        json.dumps(
            get_call_history(),
            indent=4
        )
    )

    print("\nANALYTICS")

    print("=" * 50)

    print(
        json.dumps(
            get_analytics(),
            indent=4
        )
    )