"""Public demo entry point with a separate temporary database per session."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).with_name("app.py")),
               init_globals={"DEMO_MODE": True}, run_name="__main__")
