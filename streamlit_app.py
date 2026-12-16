"""Streamlit Cloud entry point.

Execute the dashboard source on every Streamlit rerun. Importing dashboard.app
with a normal Python import caches the module, so button clicks may not rerun
its UI code.
"""
from pathlib import Path

dashboard_file = Path(__file__).parent / "dashboard" / "app.py"
source = dashboard_file.read_text(encoding="utf-8")
exec(compile(source, str(dashboard_file), "exec"), {"__name__": "__main__"})
