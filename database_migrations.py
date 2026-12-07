import os
import sqlite3


BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "fortans.db")


def table_exists(conn, table):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone() is not None


def ensure_column(conn, table, column, definition):
    if not table_exists(conn, table):
        return

    columns = {
        row[1]
        for row in conn.execute(f"PRAGMA table_info({table})")
    }
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def migrate():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys=ON")

    if table_exists(conn, "bookings"):
        booking_columns = (
            ("payment_method", "TEXT DEFAULT 'cash'"),
            ("payment_url", "TEXT DEFAULT ''"),
            ("company_id", "INTEGER"),
            ("group_booking_id", "INTEGER"),
            ("moyasar_invoice_id", "TEXT DEFAULT ''"),
            ("payment_status", "TEXT DEFAULT 'pending'"),
            ("manual_nightly_price", "REAL DEFAULT 0"),
            ("notes", "TEXT DEFAULT ''"),
        )
        for column, definition in booking_columns:
            ensure_column(conn, "bookings", column, definition)

        conn.execute("""
            UPDATE bookings
            SET manual_nightly_price = CASE
                WHEN nights > 0 THEN price / nights
                ELSE 0
            END
            WHERE COALESCE(manual_nightly_price, 0) <= 0
              AND COALESCE(nights, 0) > 0
        """)

        conn.execute("""
            UPDATE bookings
            SET payment_status = CASE
                WHEN paid >= price AND price > 0 THEN 'paid'
                WHEN paid > 0 THEN 'partial'
                ELSE 'pending'
            END
            WHERE COALESCE(payment_status, '') IN ('', 'pending')
        """)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_bookings_dates ON bookings(checkin, checkout)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_bookings_room_status ON bookings(room_id, status)")

    if table_exists(conn, "group_bookings"):
        for column, definition in (
            ("payment_method", "TEXT DEFAULT 'cash'"),
            ("payment_url", "TEXT DEFAULT ''"),
            ("payment_status", "TEXT DEFAULT 'pending'"),
        ):
            ensure_column(conn, "group_bookings", column, definition)

        conn.execute("""
            UPDATE group_bookings
            SET payment_status = CASE
                WHEN paid >= total AND total > 0 THEN 'paid'
                WHEN paid > 0 THEN 'partial'
                ELSE 'pending'
            END
            WHERE COALESCE(payment_status, '') IN ('', 'pending')
        """)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_group_bookings_dates ON group_bookings(checkin, checkout)")

    if table_exists(conn, "group_booking_rooms"):
        ensure_column(
            conn,
            "group_booking_rooms",
            "nightly_price",
            "REAL DEFAULT 0",
        )

        conn.execute("""
            UPDATE group_booking_rooms
            SET nightly_price = CASE
                WHEN EXISTS (
                    SELECT 1
                    FROM group_bookings gb
                    WHERE gb.id = group_booking_rooms.group_booking_id
                      AND gb.checkin IS NOT NULL
                      AND gb.checkout IS NOT NULL
                      AND julianday(gb.checkout) > julianday(gb.checkin)
                ) THEN price / (
                    SELECT julianday(gb.checkout) - julianday(gb.checkin)
                    FROM group_bookings gb
                    WHERE gb.id = group_booking_rooms.group_booking_id
                )
                ELSE 0
            END
            WHERE COALESCE(nightly_price, 0) <= 0
        """)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_group_rooms_room ON group_booking_rooms(room_id)")

    conn.commit()
    conn.close()


if __name__ == "__main__":
    migrate()
