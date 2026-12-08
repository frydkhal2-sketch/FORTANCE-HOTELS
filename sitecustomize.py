"""No startup monkey-patching.

App repairs are handled explicitly by ``fix_app.py`` before the web server
starts. Keeping this module side-effect free prevents edits to app.py during
normal Python interpreter startup.
"""
