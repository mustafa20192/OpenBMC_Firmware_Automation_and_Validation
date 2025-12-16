#!/usr/bin/env python3
"""
Quick validation script for OpenBMC connectivity

This script tests basic connectivity to a BMC before running the full test suite.
"""

import sys
import argparse
import yaml
from pathlib import Path

try:
    from openbmc.ssh_client import SSHClient
    from openbmc.ipmi_client import IPMIClient
    from openbmc.redfish_client import RedfishClient
except ImportError:
    print("Error: Required modules not found. Please install dependencies:")
    print("  pip install -r requirements.txt")
    sys.exit(1)


def test_ssh(config):
    """Test SSH connectivity"""
    print("Testing SSH connection...")
    try:
        client = SSHClient(
            hostname=config['hostname'],
            username=config['username'],
            password=config['password'],
            port=config.get('ssh_port', 22)
        )
        if client.connect():
            rc, stdout, stderr = client.execute_command("uname -a")
            if rc == 0:
                print(f"  ✓ SSH: Connected successfully")
                print(f"    System: {stdout.strip()[:60]}")
                client.disconnect()
                return True
            else:
                print(f"  ✗ SSH: Command execution failed")
                return False
        else:
            print(f"  ✗ SSH: Connection failed")
            return False
    except Exception as e:
        print(f"  ✗ SSH: {e}")
        return False


def test_ipmi(config):
    """Test IPMI connectivity"""
    print("Testing IPMI connection...")
    try:
        client = IPMIClient(
            hostname=config['hostname'],
            username=config['username'],
            password=config['password'],
            interface=config.get('ipmi_interface', 'lanplus')
        )
        status = client.get_chassis_status()
        print(f"  ✓ IPMI: Connected successfully")
        print(f"    Power: {'ON' if status.power_on else 'OFF'}")
        return True
    except Exception as e:
        print(f"  ✗ IPMI: {e}")
        return False


def test_redfish(config):
    """Test Redfish connectivity"""
    print("Testing Redfish connection...")
    try:
        client = RedfishClient(
            hostname=config['hostname'],
            username=config['username'],
            password=config['password'],
            port=config.get('redfish_port', 443),
            verify_ssl=config.get('redfish_verify_ssl', False)
        )
        root = client.get_service_root()
        version = root.get('RedfishVersion', 'Unknown')
        print(f"  ✓ Redfish: Connected successfully")
        print(f"    Version: {version}")
        return True
    except Exception as e:
        print(f"  ✗ Redfish: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Validate OpenBMC connectivity before running tests'
    )
    parser.add_argument(
        '--config',
        default='config/targets.yaml',
        help='Path to configuration file (default: config/targets.yaml)'
    )
    parser.add_argument(
        '--target',
        default='default',
        help='Target BMC to test (default: default)'
    )
    args = parser.parse_args()
    
    # Load configuration
    config_path = Path(args.config)
    if not config_path.exists():
        print(f"Error: Configuration file not found: {args.config}")
        print("Please create config/targets.yaml from config/targets.yaml.example")
        sys.exit(1)
    
    with open(config_path, 'r') as f:
        config_data = yaml.safe_load(f)
    
    targets = config_data.get('targets', {})
    if args.target not in targets:
        print(f"Error: Target '{args.target}' not found in configuration")
        print(f"Available targets: {', '.join(targets.keys())}")
        sys.exit(1)
    
    bmc_config = targets[args.target]
    
    print("=" * 70)
    print("OpenBMC Connectivity Validation")
    print("=" * 70)
    print(f"Target: {args.target}")
    print(f"BMC: {bmc_config['hostname']}")
    print(f"User: {bmc_config['username']}")
    print("=" * 70)
    print()
    
    # Run tests
    results = {
        'ssh': test_ssh(bmc_config),
        'ipmi': test_ipmi(bmc_config),
        'redfish': test_redfish(bmc_config)
    }
    
    print()
    print("=" * 70)
    print("Summary")
    print("=" * 70)
    
    passed = sum(results.values())
    total = len(results)
    
    for protocol, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {protocol.upper():10s} : {status}")
    
    print()
    print(f"Result: {passed}/{total} tests passed")
    
    if passed == total:
        print()
        print("✓ All connectivity tests passed!")
        print("  You can now run the full test suite:")
        print(f"    pytest tests/ --target={args.target}")
        return 0
    else:
        print()
        print("✗ Some connectivity tests failed.")
        print("  Please check your BMC configuration and network connectivity.")
        return 1


if __name__ == '__main__':
    sys.exit(main())
