@echo off
REM Create ZIP distribution package for CDP Network Discovery Tool
REM Author: Mark Oldham

echo Creating distribution package...
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not available in PATH
    echo Please ensure Python is installed and added to PATH
    pause
    exit /b 1
)

REM Check if dist directory exists
if not exist "dist\" (
    echo Error: dist directory does not exist
    echo Please run build_exe.bat first to create the executable
    pause
    exit /b 1
)

REM Check if executable exists
if not exist "dist\cdp_walk.exe" (
    echo Error: cdp_walk.exe does not exist in dist directory
    echo Please run build_exe.bat first to create the executable
    pause
    exit /b 1
)

REM Run the distribution creation script
python create_distribution.py

if errorlevel 1 (
    echo.
    echo Error: Failed to create distribution package
    pause
    exit /b 1
)

echo.
echo Distribution package created successfully!
echo The ZIP file is ready for distribution.
echo.
pause