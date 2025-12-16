"""Pytest configuration and fixtures for OpenBMC automation tests"""

import pytest
import yaml
import logging
from pathlib import Path
from openbmc.ssh_client import SSHClient
from openbmc.ipmi_client import IPMIClient
from openbmc.redfish_client import RedfishClient
from openbmc.power_controller import PowerController


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def pytest_addoption(parser):
    """Add custom command line options"""
    parser.addoption(
        "--target",
        action="store",
        default="default",
        help="Target BMC to test (from targets.yaml)"
    )
    parser.addoption(
        "--config",
        action="store",
        default="config/targets.yaml",
        help="Path to configuration file"
    )
    parser.addoption(
        "--firmware-image",
        action="store",
        default=None,
        help="Path to firmware image for update tests"
    )


def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "stress: mark test as stress test (may take longer)"
    )
    config.addinivalue_line(
        "markers", "firmware_update: mark test as firmware update test (destructive)"
    )
    config.addinivalue_line(
        "markers", "simulation: mark test as requiring simulation/hardware control"
    )


@pytest.fixture(scope="session")
def test_config(request):
    """Load test configuration from YAML file"""
    config_path = request.config.getoption("--config")
    
    if not Path(config_path).exists():
        pytest.exit(f"Configuration file not found: {config_path}")
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    return config


@pytest.fixture(scope="session")
def target_name(request):
    """Get target BMC name from command line"""
    return request.config.getoption("--target")


@pytest.fixture(scope="session")
def bmc_config(test_config, target_name):
    """Get BMC configuration for selected target"""
    targets = test_config.get('targets', {})
    
    if target_name not in targets:
        pytest.exit(f"Target '{target_name}' not found in configuration")
    
    return targets[target_name]


@pytest.fixture(scope="session")
def ssh_client(bmc_config):
    """Create SSH client for BMC"""
    client = SSHClient(
        hostname=bmc_config['hostname'],
        username=bmc_config['username'],
        password=bmc_config['password'],
        port=bmc_config.get('ssh_port', 22)
    )
    
    if not client.connect():
        pytest.exit(f"Failed to connect to BMC via SSH: {bmc_config['hostname']}")
    
    yield client
    
    client.disconnect()


@pytest.fixture(scope="session")
def ipmi_client(bmc_config):
    """Create IPMI client for BMC"""
    client = IPMIClient(
        hostname=bmc_config['hostname'],
        username=bmc_config['username'],
        password=bmc_config['password'],
        interface=bmc_config.get('ipmi_interface', 'lanplus')
    )
    
    # Test IPMI connectivity
    try:
        client.get_chassis_status()
    except Exception as e:
        pytest.exit(f"Failed to connect to BMC via IPMI: {e}")
    
    return client


@pytest.fixture(scope="session")
def redfish_client(bmc_config):
    """Create Redfish client for BMC"""
    client = RedfishClient(
        hostname=bmc_config['hostname'],
        username=bmc_config['username'],
        password=bmc_config['password'],
        port=bmc_config.get('redfish_port', 443),
        verify_ssl=bmc_config.get('redfish_verify_ssl', False)
    )
    
    # Test Redfish connectivity
    try:
        client.get_service_root()
    except Exception as e:
        pytest.exit(f"Failed to connect to BMC via Redfish: {e}")
    
    return client


@pytest.fixture(scope="session")
def bmc_clients(ssh_client, ipmi_client, redfish_client):
    """Provide all BMC clients in a dictionary"""
    return {
        'ssh': ssh_client,
        'ipmi': ipmi_client,
        'redfish': redfish_client
    }


@pytest.fixture(scope="session")
def power_controller(ipmi_client, redfish_client, ssh_client):
    """Create power controller with all available clients"""
    return PowerController(
        ipmi_client=ipmi_client,
        redfish_client=redfish_client,
        ssh_client=ssh_client
    )


@pytest.fixture
def log_file(request):
    """Provide path for test-specific log file"""
    test_name = request.node.name
    log_dir = Path("reports/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    
    log_path = log_dir / f"{test_name}.log"
    return str(log_path)


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers and skip conditions"""
    # Skip stress tests unless explicitly requested
    if not config.getoption("-m"):
        skip_stress = pytest.mark.skip(reason="Use -m stress to run stress tests")
        for item in items:
            if "stress" in item.keywords:
                item.add_marker(skip_stress)
    
    # Skip firmware update tests unless explicitly requested
    skip_fw = pytest.mark.skip(reason="Use -m firmware_update to run firmware update tests")
    for item in items:
        if "firmware_update" in item.keywords:
            if not config.getoption("-m") or "firmware_update" not in config.getoption("-m"):
                item.add_marker(skip_fw)


def pytest_html_report_title(report):
    """Customize HTML report title"""
    report.title = "OpenBMC Firmware Validation Report"


@pytest.fixture(scope="session", autouse=True)
def test_session_info(bmc_config):
    """Log test session information"""
    logger = logging.getLogger(__name__)
    logger.info("=" * 80)
    logger.info("OpenBMC Firmware Automation Test Session")
    logger.info(f"Target BMC: {bmc_config['hostname']}")
    logger.info(f"Username: {bmc_config['username']}")
    logger.info("=" * 80)
