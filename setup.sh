#!/bin/bash
# Setup script for OpenBMC Firmware Automation Framework

set -e

echo "=================================================="
echo "OpenBMC Firmware Automation Framework Setup"
echo "=================================================="
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "  Found Python $python_version"

required_version="3.9"
if ! python3 -c "import sys; exit(0 if sys.version_info >= (3,9) else 1)"; then
    echo "  ✗ Error: Python 3.9 or higher is required"
    exit 1
fi
echo "  ✓ Python version is compatible"
echo ""

# Check for ipmitool
echo "Checking for ipmitool..."
if command -v ipmitool &> /dev/null; then
    ipmitool_version=$(ipmitool -V 2>&1 | head -1)
    echo "  ✓ Found: $ipmitool_version"
else
    echo "  ✗ ipmitool not found"
    echo "    Please install ipmitool:"
    echo "      Ubuntu/Debian: sudo apt-get install ipmitool"
    echo "      RHEL/CentOS:   sudo yum install ipmitool"
    echo "      macOS:         brew install ipmitool"
    exit 1
fi
echo ""

# Create virtual environment (optional)
read -p "Create Python virtual environment? (recommended) [y/N]: " create_venv
if [[ $create_venv =~ ^[Yy]$ ]]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    echo "  ✓ Virtual environment created and activated"
    echo ""
fi

# Install Python dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
echo "  ✓ Dependencies installed"
echo ""

# Create configuration
echo "Setting up configuration..."
if [ ! -f config/targets.yaml ]; then
    cp config/targets.yaml.example config/targets.yaml
    echo "  ✓ Created config/targets.yaml from example"
    echo "    Please edit config/targets.yaml with your BMC details"
else
    echo "  ℹ config/targets.yaml already exists"
fi
echo ""

# Create reports directory
mkdir -p reports/logs
echo "  ✓ Created reports directory"
echo ""

# Test installation
echo "Testing installation..."
python3 -c "
try:
    import pytest
    import yaml
    import paramiko
    import requests
    print('  ✓ All required packages imported successfully')
except ImportError as e:
    print(f'  ✗ Import error: {e}')
    exit(1)
"
echo ""

echo "=================================================="
echo "Setup Complete!"
echo "=================================================="
echo ""
echo "Next steps:"
echo "  1. Edit config/targets.yaml with your BMC details:"
echo "       nano config/targets.yaml"
echo ""
echo "  2. Validate connectivity:"
echo "       python3 validate_connectivity.py"
echo ""
echo "  3. Run your first test:"
echo "       pytest tests/ipmi/test_ipmi_operations.py::TestIPMIChassis::test_chassis_status -v"
echo ""
echo "  4. View documentation:"
echo "       cat GETTING_STARTED.md"
echo ""

if [[ $create_venv =~ ^[Yy]$ ]]; then
    echo "Note: Virtual environment activated. To reactivate later:"
    echo "  source venv/bin/activate"
    echo ""
fi

echo "For help, see:"
echo "  - README.md           : Complete documentation"
echo "  - GETTING_STARTED.md  : Beginner's guide"
echo "  - QUICK_REFERENCE.md  : Command quick reference"
echo ""
echo "Happy testing! 🚀"
