---
name: python3-isolated-venv
description: Always call python3 and install Python packages only into the project's .venv, never the system Python (Windows or Linux)
metadata:
  type: feedback
---

The user said on 2026-12-12: always use `python3` (not `python` or `py`), and always install packages in an isolated environment, never into the system's Python on Windows.

**Why:** they do not want the system Python touched; and they want the same command name on both machines (Linux and the Windows machine at D:\claude\jucstic-12).
**How to apply:** packages go into the project's `.venv/` (gitignored) through `tools/venv.sh` (Windows: `tools\run.cmd venv`), which uses uv with its cache in `.cache/uv`. On Windows the global `python3` is only the Microsoft Store stub, so venv.sh adds `.venv\Scripts\python3.exe` and the scripts put `.venv` first on PATH (`tools/platform.sh`). Run tools as `.venv/bin/python3` (Linux), `.venv\Scripts\python3` or `tools\run.cmd x.py` (Windows). Never `pip install` globally or `apt install python3-*` for project packages. The system Python is only the base the venv is built from. See [[project-files-stay-in-project]].
