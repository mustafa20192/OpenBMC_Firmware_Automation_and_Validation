@echo off
REM Setup script for OpenBMC Firmware Automation Framework (Windows)

echo ==================================================
echo OpenBMC Firmware Automation Framework Setup
echo ==================================================
echo.

REM Check Python version
echo Checking Python version...
python --version 2>NUL
if errorlevel 1 (
    echo   X Error: Python not found
    echo     Please install Python 3.9 or higher from python.org
    exit /b 1
)
echo   + Python found
echo.

REM Create virtual environment (optional)
set /p create_venv="Create Python virtual environment? (recommended) [y/N]: "
if /i "%create_venv%"=="y" (
    echo Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo   + Virtual environment created and activated
    echo.
)

REM Install Python dependencies
echo Installing Python dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
echo   + Dependencies installed
echo.

REM Create configuration
echo Setting up configuration...
if not exist config\targets.yaml (
    copy config\targets.yaml.example config\targets.yaml
    echo   + Created config\targets.yaml from example
    echo     Please edit config\targets.yaml with your BMC details
) else (
    echo   i config\targets.yaml already exists
)
echo.

REM Create reports directory
if not exist reports\logs mkdir reports\logs
echo   + Created reports directory
echo.

REM Test installation
echo Testing installation...
python -c "import pytest, yaml, paramiko, requests; print('  + All required packages imported successfully')"
if errorlevel 1 (
    echo   X Import error
    exit /b 1
)
echo.

echo ==================================================
echo Setup Complete!
echo ==================================================
echo.
echo Next steps:
echo   1. Edit config\targets.yaml with your BMC details:
echo        notepad config\targets.yaml
echo.
echo   2. Validate connectivity:
echo        python validate_connectivity.py
echo.
echo   3. Run your first test:
echo        pytest tests\ipmi\test_ipmi_operations.py::TestIPMIChassis::test_chassis_status -v
echo.
echo   4. View documentation:
echo        type GETTING_STARTED.md
echo.

if /i "%create_venv%"=="y" (
    echo Note: Virtual environment activated. To reactivate later:
    echo   venv\Scripts\activate.bat
    echo.
)

echo For help, see:
echo   - README.md           : Complete documentation
echo   - GETTING_STARTED.md  : Beginner's guide
echo   - QUICK_REFERENCE.md  : Command quick reference
echo.
echo Happy testing! ^>^>^>
pause
