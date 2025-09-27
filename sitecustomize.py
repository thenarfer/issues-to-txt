"""
Ensure pytest in this project does NOT auto-load external plugins from the
global Python environment (e.g., pytest_postgresql, pytest_django, etc.).
This avoids unrelated ImportErrors in local/conda installs.

Python imports 'site' on startup, which imports this module if present on sys.path.
"""
import os
os.environ.setdefault("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
