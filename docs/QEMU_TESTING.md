# OpenBMC QEMU Testing Guide

This guide explains how to test the OpenBMC Firmware Automation Framework using QEMU when you don't have physical BMC hardware available.

## Overview

QEMU allows you to run a virtualized OpenBMC instance on your development machine, making it ideal for:
- Framework development and testing
- CI/CD integration testing
- Learning OpenBMC without hardware
- Rapid prototyping

## Prerequisites

### System Requirements
- **OS**: Linux (Ubuntu 20.04+ recommended, or WSL2 on Windows)
- **RAM**: 8GB minimum, 16GB recommended
- **Disk**: 50GB free space for build artifacts
- **CPU**: Multi-core recommended (build can take 30min-2hrs)

### Required Packages

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install -y git python3 python3-pip \
    build-essential chrpath cpio diffstat gawk wget \
    texinfo gcc-multilib

# For WSL2 users
# Make sure you have WSL2 installed and configured
```

## Step 1: Clone and Build OpenBMC

### 1.1 Clone OpenBMC Repository

```bash
# Clone to your home directory or preferred location
cd ~
git clone https://github.com/openbmc/openbmc.git
cd openbmc
```

### 1.2 Initialize Build Environment

```bash
# Set template configuration for Phosphor (default OpenBMC)
export TEMPLATECONF=meta-phosphor/conf/templates/default

# Source the build environment setup
# This creates a build directory and configures BitBake
source oe-init-build-env build/qemuarm
```

You'll be placed in `~/openbmc/build/qemuarm` directory.

### 1.3 Configure Build (Optional)

Edit `conf/local.conf` to optimize build settings:

```bash
# Increase build threads based on your CPU cores
# For 8 cores:
BB_NUMBER_THREADS = "8"
PARALLEL_MAKE = "-j8"

# Enable shared state cache to speed up rebuilds
SSTATE_DIR = "${TOPDIR}/../sstate-cache"
```

### 1.4 Build OpenBMC Image

```bash
# This will take 30 minutes to 2 hours on first build
# Subsequent builds are much faster due to caching
bitbake obmc-phosphor-image
```

Build progress will show tasks being executed. When complete, you'll see:
```
NOTE: Tasks Summary: Attempted 5674 tasks of which 0 didn't need to be rerun and all succeeded.
```

## Step 2: Run QEMU BMC

### 2.1 Start QEMU with Port Forwarding

```bash
# Make sure you're in the build environment
cd ~/openbmc
source oe-init-build-env build/qemuarm

# Start QEMU with SLIRP networking (no sudo required)
runqemu qemuarm nographic slirp
```

This starts QEMU with:
- **SSH**: localhost:2222 → BMC:22
- **Telnet**: localhost:2323 → BMC:23
- **Serial Console**: Attached to terminal

### 2.2 Wait for Boot

The BMC takes 30-60 seconds to boot. You'll see boot messages ending with:

```
Phosphor OpenBMC (Phosphor OpenBMC Project Reference Distro) 3.0.0-dev qemuarm

qemuarm login:
```

### 2.3 Access the BMC

**Option 1: SSH Access** (Recommended for automation)
```bash
# From another terminal
ssh -p 2222 root@127.0.0.1
# Password: 0penBmc (with zero)
```

**Option 2: Serial Console**
```bash
# Login at the console prompt
Username: root
Password: 0penBmc
```

**Option 3: Telnet**
```bash
telnet localhost 2323
```

## Step 3: Configure Framework for QEMU

### 3.1 Update Configuration File

Edit `config/targets.yaml`:

```yaml
targets:
  default:
    hostname: "127.0.0.1"
    username: "root"
    password: "0penBmc"
    ssh_port: 2222
    ipmi_interface: "lanplus"
    redfish_port: 8443
    redfish_verify_ssl: false

test_config:
  timeouts:
    power_on: 120
    power_off: 120
    bmc_reboot: 300
    firmware_update: 600
  
  stress_tests:
    power_cycle_count: 5      # Reduced for QEMU
    rapid_toggle_count: 10
    sensor_reading_count: 5
```

### 3.2 Test Connectivity

```bash
cd FW_AUTOMATION
python3 validate_connectivity.py
```

Expected output:
```
✓ SSH: Connected successfully
✗ IPMI: Not available in QEMU
✗ Redfish: Service not running in basic QEMU
```

## Step 4: Run Tests Against QEMU

### 4.1 SSH-Based Tests (Fully Supported)

```bash
# Test log collection
pytest tests/logs/ -v -k "journalctl or dmesg" --tb=short

# Test system monitoring
pytest tests/ -v -k "disk_space or memory" --tb=short
```

### 4.2 What Works in QEMU

✅ **Fully Functional**:
- SSH connections and command execution
- Log collection (journalctl, dmesg)
- File operations
- System information queries
- Process monitoring
- Network configuration

⚠️ **Limited Functionality**:
- IPMI commands (requires hardware simulation)
- Redfish API (needs additional configuration)
- Sensor readings (simulated/limited)
- Power control (simulated)

❌ **Not Available**:
- Hardware sensor data
- Physical power control
- Hardware-specific features
- Firmware flashing

## Advanced: Running QEMU in Background

### Create Startup Script

```bash
cat > ~/start_qemu_bmc.sh << 'EOF'
#!/bin/bash
cd ~/openbmc
export TEMPLATECONF=meta-phosphor/conf/templates/default
source oe-init-build-env build/qemuarm > /dev/null 2>&1

nohup runqemu qemuarm nographic slirp > /tmp/qemu_bmc.log 2>&1 &
QEMU_PID=$!
echo $QEMU_PID > /tmp/qemu_bmc.pid
echo "QEMU BMC started with PID: $QEMU_PID"
echo "SSH: ssh -p 2222 root@127.0.0.1"
echo "Logs: tail -f /tmp/qemu_bmc.log"
EOF

chmod +x ~/start_qemu_bmc.sh
```

### Usage

```bash
# Start QEMU BMC
~/start_qemu_bmc.sh

# Check status
ps -p $(cat /tmp/qemu_bmc.pid)

# View logs
tail -f /tmp/qemu_bmc.log

# Stop QEMU
kill $(cat /tmp/qemu_bmc.pid)
```

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Test with QEMU BMC

on: [push, pull_request]

jobs:
  qemu-tests:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Cache OpenBMC Build
        uses: actions/cache@v3
        with:
          path: ~/openbmc/build/qemuarm
          key: openbmc-qemuarm-${{ hashFiles('**/openbmc-revision') }}
      
      - name: Build OpenBMC
        run: |
          cd ~
          git clone --depth=1 https://github.com/openbmc/openbmc.git
          cd openbmc
          TEMPLATECONF=meta-phosphor/conf/templates/default \
            source setup qemuarm
          bitbake obmc-phosphor-image
      
      - name: Start QEMU BMC
        run: |
          cd ~/openbmc
          source oe-init-build-env build/qemuarm
          runqemu qemuarm nographic slirp &
          sleep 60  # Wait for boot
      
      - name: Run Tests
        run: |
          pip install -r requirements.txt
          pytest tests/ -v --tb=short
```

## Troubleshooting

### QEMU Won't Start

**Issue**: `runqemu: command not found`
```bash
# Make sure you sourced the build environment
cd ~/openbmc
source oe-init-build-env build/qemuarm
```

**Issue**: Port already in use
```bash
# Check for existing QEMU process
ps aux | grep qemu-system-arm
kill <PID>

# Or use different ports
runqemu qemuarm nographic slirp publicvnc
```

### SSH Connection Fails

**Issue**: Connection refused on port 2222
```bash
# Check if QEMU is running
ps aux | grep qemu-system-arm

# Check if port is listening
netstat -tlnp | grep 2222

# View QEMU logs
tail -f /tmp/qemu_bmc.log

# Wait longer - BMC takes time to boot
sleep 30 && ssh -p 2222 root@127.0.0.1
```

### Build Failures

**Issue**: Insufficient disk space
```bash
# Check available space (need ~50GB)
df -h

# Clean build artifacts
cd ~/openbmc/build/qemuarm
rm -rf tmp/
```

**Issue**: Missing dependencies
```bash
# Install all required packages
sudo apt-get install -y git python3 python3-pip \
    build-essential chrpath cpio diffstat gawk wget \
    texinfo gcc-multilib
```

### Slow Build Times

**Optimize build configuration**:
```bash
# Edit conf/local.conf
BB_NUMBER_THREADS = "8"        # Match your CPU cores
PARALLEL_MAKE = "-j8"          # Match your CPU cores
SSTATE_DIR = "${TOPDIR}/../sstate-cache"
DL_DIR = "${TOPDIR}/../downloads"
```

## Best Practices

1. **Use QEMU for Development**: Perfect for testing framework changes without hardware
2. **Cache Builds**: Reuse built artifacts for faster iteration
3. **Background Execution**: Run QEMU in background during development
4. **Log Monitoring**: Keep logs available for debugging
5. **Version Control**: Pin OpenBMC version for reproducible builds

## Resources

- [OpenBMC Documentation](https://github.com/openbmc/docs)
- [OpenBMC QEMU Guide](https://github.com/openbmc/docs/blob/master/development/dev-environment.md)
- [Yocto Project](https://www.yoctoproject.org/)
- [QEMU Documentation](https://www.qemu.org/documentation/)

## Summary

QEMU provides an excellent environment for:
- ✅ Framework development and validation
- ✅ SSH-based test development
- ✅ Log analysis and parsing
- ✅ CI/CD integration
- ⚠️ Limited hardware simulation
- ❌ Not a replacement for physical hardware testing

For production validation, always test against real BMC hardware!
