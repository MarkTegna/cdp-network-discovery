@echo off
REM CDP Network Discovery Tool - PyInstaller Build Script
REM Author: Mark Oldham
REM Version: 1.2.35 - COM-only Visio integration (no templates)

echo ========================================
echo CDP Network Discovery Tool Build Script
echo ========================================
echo.

REM Increment build number
echo Incrementing build number...
python increment_build.py
if errorlevel 1 (
    echo ERROR: Failed to increment build number
    pause
    exit /b 1
)
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.11+ and ensure it's in your PATH
    pause
    exit /b 1
)

REM Check if PyInstaller is installed
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo PyInstaller not found. Installing PyInstaller...
    pip install pyinstaller
    if errorlevel 1 (
        echo ERROR: Failed to install PyInstaller
        pause
        exit /b 1
    )
)

REM Check if required dependencies are installed
echo Checking dependencies...
python -c "import netmiko, openpyxl" >nul 2>&1
if errorlevel 1 (
    echo Installing required dependencies...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install dependencies
        pause
        exit /b 1
    )
)

REM Clean previous build artifacts
echo Cleaning previous build artifacts...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
if exist "cdp_walk.spec" del "cdp_walk.spec"

REM Create the executable with PyInstaller
echo.
echo Building Windows executable...
echo This may take several minutes...
echo.

python -m PyInstaller ^
    --onefile ^
    --console ^
    --name "cdp_walk" ^
    --add-data "cdp_walker.ini;." ^
    --hidden-import "netmiko.cisco.cisco_ios" ^
    --hidden-import "netmiko.cisco.cisco_xe" ^
    --hidden-import "netmiko.cisco.cisco_nxos" ^
    --hidden-import "netmiko.ssh_dispatcher" ^
    --hidden-import "openpyxl.workbook" ^
    --hidden-import "openpyxl.worksheet" ^
    --hidden-import "openpyxl.styles" ^
    --hidden-import "openpyxl.utils" ^
    --hidden-import "win32com.client" ^
    --hidden-import "pythoncom" ^
    --collect-all "netmiko" ^
    --collect-all "openpyxl" ^
    cdp_walk.py

if errorlevel 1 (
    echo.
    echo ERROR: PyInstaller build failed
    echo Check the output above for error details
    pause
    exit /b 1
)

REM Check if executable was created successfully
if not exist "dist\cdp_walk.exe" (
    echo.
    echo ERROR: Executable was not created successfully
    pause
    exit /b 1
)

REM Copy supporting files to dist directory
echo.
echo Copying supporting files...
copy "README.md" "dist\" >nul 2>&1
copy "requirements.txt" "dist\" >nul 2>&1
copy "cdp_walker.ini" "dist\" >nul 2>&1

REM Create a sample configuration file in dist
echo Creating sample configuration in dist directory...
echo [connection] > "dist\cdp_walker_sample.ini"
echo max_depth = 1 >> "dist\cdp_walker_sample.ini"
echo concurrency = 10 >> "dist\cdp_walker_sample.ini"
echo dns_lookup = False >> "dist\cdp_walker_sample.ini"
echo strict_hostkey_check = False >> "dist\cdp_walker_sample.ini"
echo. >> "dist\cdp_walker_sample.ini"
echo [output] >> "dist\cdp_walker_sample.ini"
echo output_dir = ./reports >> "dist\cdp_walker_sample.ini"
echo generate_visio = True >> "dist\cdp_walker_sample.ini"
echo. >> "dist\cdp_walker_sample.ini"
echo [discovery] >> "dist\cdp_walker_sample.ini"

REM Display build completion information
echo.
echo ========================================
echo BUILD COMPLETED SUCCESSFULLY!
echo ========================================
echo.
echo Executable location: dist\cdp_walk.exe
echo Supporting files copied to dist\ directory
echo.
echo New in v1.2.x: Microsoft Visio integration via pywin32 COM interface
echo Use --generate-visio flag to create professional network diagrams
echo Visio integration uses native Windows COM interface (no templates required)
echo.
echo File size information:
for %%f in ("dist\cdp_walk.exe") do echo Executable size: %%~zf bytes
echo.
echo To test the executable:
echo   cd dist
echo   cdp_walk.exe --help
echo.
echo To distribute:
echo   Copy the entire dist\ directory contents
echo   All dependencies are included in the executable
echo.
echo ========================================

REM Test the executable automatically
echo.
echo Testing executable...
cd dist
cdp_walk.exe --help
if errorlevel 1 (
    echo.
    echo WARNING: Executable test failed
) else (
    echo.
    echo Executable test successful!
)
cd ..

echo.
echo Build script completed.