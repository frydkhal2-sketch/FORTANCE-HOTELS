"""Repair the legacy database-initialization block before starting the app.

The repository previously relied on a fragile text substitution that only
partially repaired ``app.py``. This script makes the repair deterministic,
keeps the existing database schema, and refuses to write invalid Python.
"""

from pathlib import Path
import ast


APP_FILE = Path(__file__).with_name("app.py")


def repair_app() -> bool:
    source = APP_FILE.read_text(encoding="utf-8")
    original = source

    schema_start = source.find('    conn.executescript("""')
    expenses_start = source.find(
        "    CREATE TABLE IF NOT EXISTS expenses (", schema_start
    )
    if schema_start < 0 or expenses_start < 0:
        raise RuntimeError("Could not find the database schema in app.py")

    # Close executescript immediately after the final table definition.
    expenses_end = source.find("\n    );", expenses_start)
    if expenses_end < 0:
        raise RuntimeError("Could not find the end of the expenses table")
    expenses_end += len("\n    );")

    next_section = source.find("    # أعمدة إضافية للحجوزات القديمة والجديدة", expenses_end)
    if next_section < 0:
        raise RuntimeError("Could not find the database migration section")

    # The legacy file may already have the SQL string closed by the old fixer.
    between = source[expenses_end:next_section]
    if '"""' not in between:
        source = source[:expenses_end] + '\n    """)\n\n' + source[expenses_end:]

    migration_start = source.find(
        "    # أعمدة إضافية للحجوزات القديمة والجديدة", expenses_end
    )
    migration_end = source.find("    # إعدادات النظام الافتراضية", migration_start)
    if migration_start < 0 or migration_end < 0:
        raise RuntimeError("Could not find the database migration boundaries")

    migration = '''    # ترقية قواعد البيانات الموجودة دون حذف بياناتها.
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

    group_columns = (
        ("payment_method", "TEXT DEFAULT 'cash'"),
        ("payment_url", "TEXT DEFAULT ''"),
        ("payment_status", "TEXT DEFAULT 'pending'"),
    )
    for column, definition in group_columns:
        ensure_column(conn, "group_bookings", column, definition)

    ensure_column(
        conn, "group_booking_rooms", "nightly_price", "REAL DEFAULT 0"
    )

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

'''
    source = source[:migration_start] + migration + source[migration_end:]

    if source == original:
        return False

    # Never leave the application file modified if the repair is incomplete.
    ast.parse(source, filename=str(APP_FILE))
    APP_FILE.write_text(source, encoding="utf-8")
    return True


if __name__ == "__main__":
    try:
        changed = repair_app()
    except (OSError, RuntimeError, SyntaxError) as error:
        raise SystemExit(f"Unable to repair app.py safely: {error}") from error
    print("Repaired app.py" if changed else "app.py is already repaired")
