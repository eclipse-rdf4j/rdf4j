#!/usr/bin/env python3
"""Run the shared RDF4J Maven test runner without changing the caller's directory."""

from pathlib import Path
import runpy
import sys

if __name__ == "__main__":
    scripts = Path(__file__).resolve().parents[4] / ".codex/skills/mvnf/scripts"
    sys.path.insert(0, str(scripts))
    runpy.run_path(str(scripts / "mvnf.py"), run_name="__main__")
