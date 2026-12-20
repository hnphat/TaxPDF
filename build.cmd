@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m PyInstaller --noconfirm --windowed --onedir --name TaxPDF --distpath dist/v5 --collect-all pypdfium2_raw --collect-all pypdfium2 --add-data "tessdata:tessdata" --exclude-module qtawesome --exclude-module qtpy app.py


