@echo off
if exist "%~dp0bin\mohede.exe" (
    "%~dp0bin\mohede.exe" %*
) else (
    python "%~dp0mohede.py" %*
)
