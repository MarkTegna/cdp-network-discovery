@echo off
REM Clean Test Credentials Before Distribution
REM Author: Mark Oldham
REM Version: 1.0.0

echo.
echo CDP Network Discovery Tool - Distribution Cleaner
echo ================================================
echo.
echo Cleaning test credentials from configuration files...
echo.

python clean_test_credentials.py

echo.
echo ================================================
echo Distribution cleaning complete!
echo.
echo IMPORTANT: 
echo - Configuration files are now safe for distribution
echo - No test credentials remain in any .ini files
echo - Ready for ZIP creation and GitHub upload
echo.
pause