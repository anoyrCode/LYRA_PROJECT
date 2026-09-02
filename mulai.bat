@echo off
REM Menyalakan JARVIS. Klik dua kali berkas ini.
REM Jendela ini harus tetap terbuka selama JARVIS dipakai.

title JARVIS
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo   Lingkungan Python belum ada.
    echo   Jalankan sekali:  python -m venv .venv
    echo   lalu:             .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

if defined ANTHROPIC_API_KEY (
    echo.
    echo   PERINGATAN: ANTHROPIC_API_KEY terpasang.
    echo   Kunci itu menimpa login langganan Anda dan JARVIS akan
    echo   menagih kredit API. Hapus dulu variabel itu.
    echo.
    pause
    exit /b 1
)

echo.
echo   Menyalakan JARVIS...
echo   Tutup jendela ini untuk menghentikannya.
echo.

".venv\Scripts\python.exe" -m jarvis.main

echo.
echo   JARVIS berhenti.
pause
