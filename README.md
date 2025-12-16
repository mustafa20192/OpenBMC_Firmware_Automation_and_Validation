# OpenBMC Firmware Automation and Validation Framework

[![CI Status](https://github.com/mustafa20192/OpenBMC_Firmware_Automation_and_Validation/workflows/OpenBMC%20Firmware%20Validation/badge.svg)](https://github.com/mustafa20192/OpenBMC_Firmware_Automation_and_Validation/actions)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Automated validation framework for OpenBMC firmware covering power control, IPMI, Redfish, sensors, firmware updates, and log triage with CI integration.**

## 🎯 Problem This Solves

OpenBMC firmware is traditionally validated manually through SSH, IPMI tools, and web UIs—a time-consuming, error-prone process that doesn't scale. This framework replaces manual validation with repeatable, automated testing that covers:

- **Power Control** - Automated power on/off/cycle/reset testing
- **IPMI Operations** - Chassis control, sensor monitoring, SEL management
- **Redfish API** - REST API validation, schema compliance, system health
- **Sensor Validation** - Temperature, voltage, fan health monitoring
- **Firmware Updates** - Automated update testing with rollback verification
- **Log Analysis** - Intelligent parsing and error pattern detection

## 🚀 Quick Start

### Prerequisites

- Python 3.9 or later
- Access to an OpenBMC device (IP, username, password) **OR** QEMU for testing
- `ipmitool` installed on your system

```bash
# Ubuntu/Debian
sudo apt-get install ipmitool

# RHEL/CentOS
sudo yum install ipmitool

# macOS
brew install ipmitool
```

**Don't have BMC hardware?** See [QEMU Testing Guide](docs/QEMU_TESTING.md) to run OpenBMC in an emulator.

### Installation

```bash
# Clone the repository
git clone https://github.com/mustafa20192/OpenBMC_Firmware_Automation_and_Validation.git
cd OpenBMC_Firmware_Automation_and_Validation

# Install Python dependencies
pip install -r requirements.txt

# Configure your BMC target
cp config/targets.yaml.example config/targets.yaml
# Edit config/targets.yaml with your BMC details
```

### Configuration

Edit `config/targets.yaml`:

```yaml
targets:
  default:
    hostname: "192.168.1.100"
    username: "root"
    password: "0penBmc"
    ssh_port: 22
    ipmi_interface: "lanplus"
    redfish_port: 443
    redfish_verify_ssl: false
```

### Run Tests

```bash
# Run all tests
pytest tests/

# Run specific test suite
pytest tests/power/              # Power control tests
pytest tests/ipmi/               # IPMI tests
pytest tests/redfish/            # Redfish API tests
pytest tests/sensors/            # Sensor validation tests
pytest tests/update/             # Firmware update tests
pytest tests/logs/               # Log analysis tests

# Run with specific target
pytest tests/ --target=bmc1

# Generate HTML report
pytest tests/ --html=reports/report.html --self-contained-html

# Run stress tests
pytest tests/ -m stress
```

## 📁 Project Structure

```
FW_AUTOMATION/
├── openbmc/                    # Core library
│   ├── ssh_client.py          # SSH connectivity
│   ├── ipmi_client.py         # IPMI operations
│   ├── redfish_client.py      # Redfish REST API
│   ├── power_controller.py    # Power control abstraction
│   └── log_parser.py          # Log analysis and triage
├── tests/                      # Test suites
│   ├── power/                 # Power control tests
│   ├── ipmi/                  # IPMI automation tests
│   ├── redfish/               # Redfish API tests
│   ├── sensors/               # Sensor health tests
│   ├── update/                # Firmware update tests
│   └── logs/                  # Log collection tests
├── config/                     # Configuration files
│   └── targets.yaml           # BMC targets configuration
├── reports/                    # Test reports and artifacts
├── .github/workflows/         # CI/CD pipelines
│   └── ci.yml                 # GitHub Actions workflow
├── conftest.py                # Pytest fixtures and configuration
├── pytest.ini                 # Pytest settings
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

## 🧪 Test Coverage

### Power Control (`tests/power/`)
- ✅ Power on/off/cycle/reset operations
- ✅ Chassis power state verification
- ✅ Reboot stress loops (configurable iterations)
- ✅ BMC reboot vs host reboot distinction
- ✅ Power state persistence across BMC reboot
- ✅ Multi-method consistency validation

### IPMI Automation (`tests/ipmi/`)
- ✅ Chassis status and power commands
- ✅ Sensor list and SDR validation
- ✅ Temperature, voltage, fan sensor validation
- ✅ Threshold breach detection
- ✅ SEL (System Event Log) management
- ✅ BMC info and FRU data retrieval

### Redfish API (`tests/redfish/`)
- ✅ Service root and resource discovery
- ✅ System and Manager resource validation
- ✅ Power control via Redfish
- ✅ Health status monitoring
- ✅ Schema compliance checks
- ✅ Sensor endpoint validation
- ✅ Log collection via Redfish

### Sensor Health (`tests/sensors/`)
- ✅ Temperature sensor range validation
- ✅ Voltage tolerance checking
- ✅ Fan operational status
- ✅ Missing sensor detection
- ✅ Threshold violation alerts
- ✅ Sensor consistency over time

### Firmware Update (`tests/update/`)
- ✅ Current firmware version retrieval
- ✅ Firmware inventory listing
- ✅ Update via Redfish
- ✅ Post-update health validation
- ✅ Update failure handling
- ✅ BMC connectivity verification

### Log Analysis (`tests/logs/`)
- ✅ Journalctl log collection
- ✅ IPMI SEL parsing
- ✅ Redfish log retrieval
- ✅ Error pattern detection
- ✅ Boot failure identification
- ✅ Hardware error detection
- ✅ Log deduplication and ranking

## 💡 Example Test Cases

### Power Cycle Stress Test
```python
def test_power_cycle_stress(power_controller):
    """Run 10 power cycles to validate stability"""
    for i in range(10):
        assert power_controller.power_cycle(
            verify=True,
            off_delay=10,
            timeout=300
        )
```

### Sensor Threshold Validation
```python
def test_sensor_thresholds(ipmi_client):
    """Validate no sensors exceed critical thresholds"""
    sensors = ipmi_client.get_sensor_list()
    violations = [s for s in sensors 
                 if 'critical' in s.status.lower()]
    assert len(violations) == 0
```

### Redfish System Health
```python
def test_system_health(redfish_client):
    """Verify system health via Redfish"""
    health = redfish_client.get_system_health()
    assert health == 'OK'
```

## 🔧 Advanced Usage

### Running Specific Tests

```bash
# Run single test
pytest tests/power/test_power_control.py::TestPowerControl::test_power_on

# Run tests by marker
pytest -m stress                    # Stress tests only
pytest -m "not stress"              # Skip stress tests
pytest -m firmware_update           # Firmware update tests

# Run with verbosity
pytest tests/ -v                    # Verbose
pytest tests/ -vv                   # More verbose
pytest tests/ -s                    # Show print output

# Run with specific Python version
python3.11 -m pytest tests/
```

### Parallel Test Execution

```bash
# Install pytest-xdist
pip install pytest-xdist

# Run tests in parallel
pytest tests/ -n auto               # Auto-detect CPU cores
pytest tests/ -n 4                  # Use 4 workers
```

### Generating Reports

```bash
# HTML report
pytest tests/ --html=reports/report.html --self-contained-html

# JUnit XML (for CI integration)
pytest tests/ --junitxml=reports/junit.xml

# JSON report
pip install pytest-json-report
pytest tests/ --json-report --json-report-file=reports/report.json

# Coverage report
pip install pytest-cov
pytest tests/ --cov=openbmc --cov-report=html
```

## 🔄 CI/CD Integration

### GitHub Actions

The project includes a complete GitHub Actions workflow (`.github/workflows/ci.yml`) that:

- Runs tests on Python 3.9, 3.10, and 3.11
- Tests against multiple BMC targets
- Generates and uploads test reports
- Runs nightly stress tests
- Performs code quality checks

**Setup:**

1. Add secrets to your GitHub repository:
   - `BMC_HOSTNAME`
   - `BMC_USERNAME`
   - `BMC_PASSWORD`

2. Push to trigger the workflow:
```bash
git push origin main
```

### Jenkins Integration

```groovy
pipeline {
    agent any
    stages {
        stage('Install Dependencies') {
            steps {
                sh 'pip install -r requirements.txt'
            }
        }
        stage('Run Tests') {
            steps {
                sh 'pytest tests/ --junitxml=reports/junit.xml'
            }
        }
    }
    post {
        always {
            junit 'reports/junit.xml'
        }
    }
}
```

### Azure DevOps

```yaml
trigger:
  - main

pool:
  vmImage: 'ubuntu-latest'

steps:
- task: UsePythonVersion@0
  inputs:
    versionSpec: '3.11'

- script: |
    pip install -r requirements.txt
    pytest tests/ --junitxml=reports/junit.xml
  displayName: 'Run Tests'

- task: PublishTestResults@2
  inputs:
    testResultsFiles: 'reports/junit.xml'
```

## 🎯 Use Cases

### Nightly Regression Testing
```bash
# Schedule via cron
0 2 * * * cd /path/to/FW_AUTOMATION && pytest tests/ --html=reports/nightly.html
```

### Pre-Release Validation
```bash
# Full validation suite
pytest tests/ --target=production_bmc -m "not stress"

# Stress testing
pytest tests/ --target=production_bmc -m stress
```

### Firmware Update Validation
```bash
# Update and validate
pytest tests/update/ --firmware-image=/path/to/firmware.bin
pytest tests/ --target=updated_bmc  # Post-update validation
```

### Continuous Monitoring
```bash
# Monitor BMC health every 5 minutes
watch -n 300 'pytest tests/sensors/ tests/logs/ --quiet'
```

## 📊 Sample Test Output

```
================================= test session starts ==================================
platform linux -- Python 3.11.0, pytest-7.4.0
collected 47 items

tests/power/test_power_control.py::test_get_power_state PASSED              [  2%]
tests/power/test_power_control.py::test_power_on PASSED                     [  4%]
tests/power/test_power_control.py::test_power_cycle PASSED                  [  6%]
tests/ipmi/test_ipmi_operations.py::test_chassis_status PASSED              [  8%]
tests/ipmi/test_ipmi_operations.py::test_sensor_list PASSED                 [ 10%]
tests/redfish/test_redfish_api.py::test_system_health PASSED                [ 12%]
tests/sensors/test_sensor_health.py::test_temperature_sensors PASSED        [ 14%]
...

============================== 47 passed in 124.32s ================================
```

## 🛠️ Development

### Adding New Tests

1. Create test file in appropriate directory:
```python
# tests/custom/test_my_feature.py
import pytest

def test_my_feature(bmc_clients):
    """Test description"""
    # Test implementation
    pass
```

2. Run your new tests:
```bash
pytest tests/custom/ -v
```

### Extending the Framework

Add new client methods in `openbmc/`:

```python
# openbmc/custom_client.py
class CustomClient:
    def __init__(self, hostname, username, password):
        self.hostname = hostname
        # Implementation
    
    def custom_operation(self):
        # Custom logic
        pass
```

Register in `conftest.py`:

```python
@pytest.fixture(scope="session")
def custom_client(bmc_config):
    return CustomClient(
        hostname=bmc_config['hostname'],
        username=bmc_config['username'],
        password=bmc_config['password']
    )
```

## 🐛 Troubleshooting

### Common Issues

**Connection failures:**
```bash
# Verify network connectivity
ping <BMC_IP>

# Test IPMI manually
ipmitool -I lanplus -H <BMC_IP> -U <USER> -P <PASS> chassis status

# Test Redfish manually
curl -k -u <USER>:<PASS> https://<BMC_IP>/redfish/v1/
```

**SSH authentication issues:**
```bash
# Test SSH manually
ssh <USER>@<BMC_IP>

# Check SSH keys
ssh-keygen -R <BMC_IP>
```

**Test timeouts:**
```bash
# Increase timeout in pytest.ini
timeout = 600

# Or per test
pytest tests/ --timeout=600
```

## 📚 Additional Documentation

- **[Getting Started Guide](GETTING_STARTED.md)** - Step-by-step setup and first test
- **[QEMU Testing Guide](docs/QEMU_TESTING.md)** - Test without physical hardware
- **[Quick Reference](QUICK_REFERENCE.md)** - Common commands and patterns
- **[Contributing Guide](CONTRIBUTING.md)** - How to contribute
- **[Changelog](CHANGELOG.md)** - Version history and updates

## 📝 License

This project is licensed under the MIT License - see LICENSE file for details.

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📧 Contact


Mustafa - [@mustafa20192](https://github.com/mustafa20192)

Project Link: [https://github.com/mustafa20192/OpenBMC_Firmware_Automation_and_Validation](https://github.com/mustafa20192/OpenBMC_Firmware_Automation_and_Validation)

## 🌟 Why This Framework?

### For Firmware Engineers
- ✅ Catch regressions before production
- ✅ Automate repetitive validation tasks
- ✅ Reproducible test results
- ✅ Comprehensive coverage

### For DevOps Teams
- ✅ CI/CD integration ready
- ✅ Parallel execution support
- ✅ Multiple reporting formats
- ✅ Infrastructure as code

### For QA Teams
- ✅ Detailed test reports
- ✅ Error pattern detection
- ✅ Stress testing capabilities
- ✅ Multi-target support

## 🎓 Technical Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.9+ |
| Testing Framework | Pytest |
| SSH Library | Paramiko |
| HTTP Client | Requests |
| IPMI Tool | ipmitool |
| CI/CD | GitHub Actions, Jenkins, Azure DevOps |
| Protocols | SSH, IPMI, Redfish (REST API) |

## 📈 Roadmap

- [ ] Robot Framework integration
- [ ] Web-based dashboard for test results
- [ ] Slack/Teams notifications
- [ ] Hardware abstraction layer for multi-vendor support
- [ ] Performance benchmarking suite
- [ ] Ansible playbook integration

---

**Built with ❤️ for the OpenBMC community**
