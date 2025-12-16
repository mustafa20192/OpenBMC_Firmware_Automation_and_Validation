# Getting Started with OpenBMC Firmware Automation

This guide will help you get started with the OpenBMC Firmware Automation Framework.

## Prerequisites

Before you begin, ensure you have:

1. **Python 3.9 or later**
   ```bash
   python --version
   # Should show Python 3.9.0 or higher
   ```

2. **ipmitool** (for IPMI operations)
   ```bash
   # Ubuntu/Debian
   sudo apt-get install ipmitool
   
   # RHEL/CentOS
   sudo yum install ipmitool
   
   # macOS
   brew install ipmitool
   ```

3. **OpenBMC Device Access**
   - IP address or hostname
   - Username and password
   - SSH, IPMI, and Redfish access enabled

### Testing with QEMU (Optional)

If you don't have physical BMC hardware, you can use QEMU to test the framework:

1. **Build OpenBMC for QEMU**:
   ```bash
   # Clone OpenBMC (if not already done)
   git clone https://github.com/openbmc/openbmc.git
   cd openbmc
   
   # Setup build for QEMU ARM
   export TEMPLATECONF=meta-phosphor/conf/templates/default
   source oe-init-build-env build/qemuarm
   
   # Build (this takes 30min-2hrs depending on your system)
   bitbake obmc-phosphor-image
   ```

2. **Run OpenBMC in QEMU**:
   ```bash
   # Start QEMU with networking (requires the build environment)
   cd openbmc
   source oe-init-build-env build/qemuarm
   runqemu qemuarm nographic slirp
   
   # QEMU will forward ports:
   # SSH: localhost:2222 -> BMC:22
   # Telnet: localhost:2323 -> BMC:23
   ```

3. **Configure for QEMU testing**:
   ```yaml
   # config/targets.yaml
   targets:
     default:
       hostname: "127.0.0.1"
       username: "root"
       password: "0penBmc"
       ssh_port: 2222
       ipmi_interface: "lanplus"
       redfish_port: 8443
       redfish_verify_ssl: false
   ```

4. **Test QEMU BMC connectivity**:
   ```bash
   # SSH to QEMU BMC
   ssh -p 2222 root@127.0.0.1
   # Password: 0penBmc (with zero)
   ```

**Note**: QEMU BMC has limited IPMI and Redfish functionality compared to physical hardware, but is excellent for testing SSH-based operations, log collection, and framework validation.

## Step 1: Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/yourusername/FW_AUTOMATION.git
cd FW_AUTOMATION
pip install -r requirements.txt
```

## Step 2: Configuration

Create your configuration file:

```bash
cp config/targets.yaml.example config/targets.yaml
```

Edit `config/targets.yaml` with your BMC details:

```yaml
targets:
  default:
    hostname: "192.168.1.100"      # Your BMC IP
    username: "root"                # Your BMC username
    password: "0penBmc"             # Your BMC password
    ssh_port: 22
    ipmi_interface: "lanplus"
    redfish_port: 443
    redfish_verify_ssl: false
```

## Step 3: Verify Connectivity

Test basic connectivity to your BMC:

```bash
# Test SSH
ssh root@192.168.1.100

# Test IPMI
ipmitool -I lanplus -H 192.168.1.100 -U root -P 0penBmc chassis status

# Test Redfish
curl -k -u root:0penBmc https://192.168.1.100/redfish/v1/
```

## Step 4: Run Your First Test

Start with a simple test:

```bash
# Run chassis status test
pytest tests/ipmi/test_ipmi_operations.py::TestIPMIChassis::test_chassis_status -v
```

Expected output:
```
tests/ipmi/test_ipmi_operations.py::TestIPMIChassis::test_chassis_status PASSED [100%]

================================= 1 passed in 2.34s =================================
```

## Step 5: Run More Tests

Try different test suites:

```bash
# Power control tests
pytest tests/power/ -v

# Sensor health tests
pytest tests/sensors/ -v

# Redfish API tests
pytest tests/redfish/ -v

# All tests
pytest tests/ -v
```

## Step 6: Generate Reports

Create HTML reports for better visibility:

```bash
pytest tests/ --html=reports/my_first_report.html --self-contained-html
```

Open `reports/my_first_report.html` in your browser to view results.

## Common Use Cases

### Case 1: Validate After Firmware Update

```bash
# Run full validation
pytest tests/ --target=default --html=reports/post_update.html

# Check for errors
grep -i "error\|fail" reports/pytest.log
```

### Case 2: Monitor BMC Health

```bash
# Quick health check
pytest tests/sensors/test_sensor_health.py tests/ipmi/test_ipmi_operations.py::TestIPMIChassis::test_chassis_status -v
```

### Case 3: Stress Testing

```bash
# Run 10 power cycles
pytest tests/power/test_power_control.py::TestPowerControl::test_power_cycle_stress -v -m stress
```

## Next Steps

1. **Explore Test Options**
   ```bash
   pytest --help
   ```

2. **Read the Full Documentation**
   - [README.md](README.md) - Complete project documentation
   - [CONTRIBUTING.md](CONTRIBUTING.md) - Contribution guidelines

3. **Customize Tests**
   - Add your own tests in `tests/` directory
   - Modify `config/targets.yaml` for multiple BMCs
   - Adjust timeouts in `pytest.ini`

4. **Set Up CI/CD**
   - Configure GitHub Actions (see `.github/workflows/ci.yml`)
   - Add BMC credentials to repository secrets

## Troubleshooting

### Issue: Connection Timeout

```bash
# Verify network connectivity
ping <BMC_IP>

# Check firewall rules
sudo ufw status  # Ubuntu
```

### Issue: Authentication Failed

```bash
# Verify credentials
ipmitool -I lanplus -H <BMC_IP> -U <USER> -P <PASS> user list
```

### Issue: SSL Certificate Errors

Set `redfish_verify_ssl: false` in `config/targets.yaml`:

```yaml
targets:
  default:
    redfish_verify_ssl: false
```

### Issue: Test Timeouts

Increase timeout in `pytest.ini`:

```ini
[pytest]
timeout = 600  # Increase to 10 minutes
```

## Getting Help

- Open an issue on [GitHub](https://github.com/yourusername/FW_AUTOMATION/issues)
- Check existing issues for similar problems
- Review test logs in `reports/pytest.log`

## What's Next?

- Try running stress tests with `-m stress`
- Set up automated nightly tests
- Create custom test cases for your platform
- Integrate with your CI/CD pipeline

Happy testing! 🚀
