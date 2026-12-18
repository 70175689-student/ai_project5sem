@echo off
taskkill /FI "WINDOWTITLE eq Classmate AI Backend*" /F /T >nul 2>&1
taskkill /FI "WINDOWTITLE eq Classmate AI Frontend*" /F /T >nul 2>&1
echo Classmate AI stopped.
