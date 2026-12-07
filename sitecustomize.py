from pathlib import Path


def patch_app():
    app_file = Path(__file__).with_name("app.py")
    if not app_file.exists():
        return

    source = app_file.read_text(encoding="utf-8")

    broken = "    );\n\n    # أعمدة إضافية للحجوزات القديمة والجديدة"
    fixed = "    );\n    \"\"\"\n\n    # أعمدة إضافية للحجوزات القديمة والجديدة"

    if broken in source:
        source = source.replace(broken, fixed, 1)
        app_file.write_text(source, encoding="utf-8")


# Patch before Gunicorn/Flask imports app.py.
patch_app()
