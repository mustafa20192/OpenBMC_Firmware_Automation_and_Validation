# OpenBMC Automation - Quick Reference

## Installation
```bash
git clone <repo-url>
cd FW_AUTOMATION
pip install -r requirements.txt
cp config/targets.yaml.example config/targets.yaml
# Edit config/targets.yaml with your BMC details
```

## Configuration
```yaml
# config/targets.yaml
targets:
  default:
    hostname: "192.168.1.100"
    username: "root"
    password: "0penBmc"
```

## Basic Commands

### Run All Tests
```bash
pytest tests/
```

### Run Specific Test Suite
```bash
pytest tests/power/              # Power control
pytest tests/ipmi/               # IPMI operations
pytest tests/redfish/            # Redfish API
pytest tests/sensors/            # Sensor health
pytest tests/update/             # Firmware updates
pytest tests/logs/               # Log analysis
```

### Run Single Test
```bash
pytest tests/power/test_power_control.py::TestPowerControl::test_power_on -v
```

### Generate Reports
```bash
# HTML report
pytest tests/ --html=reports/report.html --self-contained-html

# JUnit XML
pytest tests/ --junitxml=reports/junit.xml

# Both
pytest tests/ --html=reports/report.html --junitxml=reports/junit.xml
```

### Test Selection

```bash
# Run stress tests
pytest tests/ -m stress

# Skip stress tests
pytest tests/ -m "not stress"

# Run firmware update tests
pytest tests/ -m firmware_update

# Run specific target
pytest tests/ --target=bmc1
```

## Verbosity Levels

```bash
pytest tests/ -q          # Quiet
pytest tests/ -v          # Verbose
pytest tests/ -vv         # More verbose
pytest tests/ -s          # Show print statements
```

## Common Use Cases

### Quick Health Check
```bash
pytest tests/sensors/ tests/ipmi/test_ipmi_operations.py::TestIPMIChassis::test_chassis_status
```

### Pre-Release Validation
```bash
pytest tests/ -m "not stress" --html=reports/pre_release.html
```

### Stress Testing
```bash
pytest tests/power/test_power_control.py::TestPowerControl::test_power_cycle_stress -v
```

### Post-Firmware Update Check
```bash
pytest tests/ --target=updated_bmc --html=reports/post_update.html
```

## Connectivity Validation

```bash
# Test BMC connectivity
python validate_connectivity.py --target=default

# Test different target
python validate_connectivity.py --target=bmc1 --config=config/targets.yaml
```

## Debugging

### Show More Details
```bash
pytest tests/ -vv --tb=long
```

### Run with PDB Debugger
```bash
pytest tests/ --pdb
```

### Show Logs
```bash
# View live logs
pytest tests/ --log-cli-level=DEBUG

# Check log file
cat reports/pytest.log
```

## Configuration Options

### Timeout (pytest.ini)
```ini
[pytest]
timeout = 300  # seconds
```

### Test Parameters (config/targets.yaml)
```yaml
test_config:
  timeouts:
    power_on: 120
    power_off: 120
    bmc_reboot: 300
  stress_tests:
    power_cycle_count: 10
  sensor_limits:
    temperature_max: 85
```

## CI/CD Integration

### GitHub Actions
```bash
# Workflow: .github/workflows/ci.yml
# Add secrets: BMC_HOSTNAME, BMC_USERNAME, BMC_PASSWORD
git push  # Triggers workflow
```

### Jenkins
```bash
# Run in Jenkins shell
pip install -r requirements.txt
pytest tests/ --junitxml=reports/junit.xml
```

## Parallel Execution

```bash
# Install plugin
pip install pytest-xdist

# Run in parallel
pytest tests/ -n auto      # Auto-detect CPUs
pytest tests/ -n 4         # Use 4 workers
```

## Test Markers

| Marker | Description |
|--------|-------------|
| `stress` | Long-running stress tests |
| `firmware_update` | Destructive firmware update tests |
| `simulation` | Tests requiring simulation capability |

## Environment Variables

```bash
# Custom config location
export PYTEST_CONFIG=custom/config.yaml

# Set target
export BMC_TARGET=production_bmc
```

## Troubleshooting

### Connection Issues
```bash
# Test manually
ping <BMC_IP>
ssh root@<BMC_IP>
ipmitool -I lanplus -H <BMC_IP> -U root -P pass chassis status
curl -k -u root:pass https://<BMC_IP>/redfish/v1/
```

### Test Timeout
```bash
# Increase timeout
pytest tests/ --timeout=600
```

### SSL Errors
```yaml
# In config/targets.yaml
redfish_verify_ssl: false
```

## Useful Pytest Options

| Option | Description |
|--------|-------------|
| `-v` | Verbose output |
| `-s` | Show print statements |
| `-x` | Stop on first failure |
| `-k "test_name"` | Run tests matching pattern |
| `--lf` | Run last failed tests |
| `--ff` | Run failed first, then others |
| `--maxfail=2` | Stop after 2 failures |
| `--tb=short` | Shorter traceback format |

## File Locations

| File | Purpose |
|------|---------|
| `config/targets.yaml` | BMC configurations |
| `pytest.ini` | Pytest settings |
| `conftest.py` | Test fixtures |
| `reports/` | Test reports and logs |
| `openbmc/` | Core libraries |
| `tests/` | Test suites |

## Quick Tips

1. **Always validate connectivity first:**
   ```bash
   python validate_connectivity.py
   ```

2. **Start with basic tests:**
   ```bash
   pytest tests/ipmi/test_ipmi_operations.py::TestIPMIChassis::test_chassis_status
   ```

3. **Generate reports for documentation:**
   ```bash
   pytest tests/ --html=reports/report.html
   ```

4. **Use markers to control test execution:**
   ```bash
   pytest tests/ -m "not stress"
   ```

5. **Check logs when tests fail:**
   ```bash
   tail -f reports/pytest.log
   ```

## Getting Help

```bash
# Pytest help
pytest --help

# List available fixtures
pytest --fixtures

# List available markers
pytest --markers

# Show test collection
pytest --collect-only tests/
```

## Resources

- **Full Documentation:** [README.md](README.md)
- **Getting Started:** [GETTING_STARTED.md](GETTING_STARTED.md)
- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md)
- **Changelog:** [CHANGELOG.md](CHANGELOG.md)
