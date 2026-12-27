@echo off
setlocal
rem Kompatibilitas lama hanya jika pengguna memilihnya secara eksplisit.
if "%MOHEDE_KLASIK%"=="1" goto klasik
set "QJS=%~dp0bin\quickjs-mandiri\qjs.exe"
if exist "%QJS%" goto jalankan
where qjs.exe >nul 2>nul
if errorlevel 1 goto belum
set "QJS=qjs.exe"
:jalankan
if "%~1"=="" goto bantuan
"%QJS%" --std "%~dp0mohede_mandiri\benih.cjs" %*
exit /b %errorlevel%
:bantuan
"%QJS%" --std "%~dp0mohede_mandiri\benih.cjs" bantuan
exit /b %errorlevel%
:belum
echo QuickJS belum tersedia. Jalankan peralatan\pasang-mandiri.ps1 atau gunakan Docker. 1>&2
exit /b 1
:klasik
python "%~dp0mohede.py" %*
exit /b %errorlevel%
