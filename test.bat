@echo off
cd /d "%~dp0"
uv run --with pytest --with pyyaml --with anthropic --with pypdf --with pillow pytest tests -v
pause
