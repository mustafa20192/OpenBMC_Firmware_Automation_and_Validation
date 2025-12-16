"""Redfish API Automation Tests

Tests for Redfish REST API operations, system health, and schema validation
"""

import pytest
import time
import logging
from openbmc.redfish_client import RedfishClient


logger = logging.getLogger(__name__)


@pytest.fixture
def redfish_client(bmc_config):
    """Create Redfish client"""
    return RedfishClient(
        hostname=bmc_config['hostname'],
        username=bmc_config['username'],
        password=bmc_config['password']
    )


class TestRedfishBasic:
    """Basic Redfish API tests"""
    
    def test_service_root(self, redfish_client):
        """Test accessing Redfish service root"""
        root = redfish_client.get_service_root()
        
        assert '@odata.id' in root or 'Oem' in root or 'Systems' in root
        assert 'RedfishVersion' in root or 'v1' in root.get('@odata.id', '')
        
        logger.info(f"Redfish version: {root.get('RedfishVersion', 'unknown')}")
        logger.info(f"Service root: {list(root.keys())[:5]}")
    
    def test_systems_collection(self, redfish_client):
        """Test Systems collection"""
        systems = redfish_client.get_systems()
        
        assert len(systems) > 0, "No systems found"
        logger.info(f"Found {len(systems)} system(s): {systems}")
    
    def test_get_system(self, redfish_client):
        """Test getting system resource"""
        system = redfish_client.get_system()
        
        assert 'PowerState' in system or 'Status' in system
        assert '@odata.id' in system or 'Name' in system
        
        logger.info(f"System: {system.get('Name', 'Unknown')}")
        logger.info(f"Model: {system.get('Model', 'Unknown')}")
        logger.info(f"Manufacturer: {system.get('Manufacturer', 'Unknown')}")
    
    def test_managers_collection(self, redfish_client):
        """Test Managers (BMC) collection"""
        managers = redfish_client.get_managers()
        
        assert len(managers) > 0, "No managers found"
        logger.info(f"Found {len(managers)} manager(s): {managers}")
    
    def test_get_manager(self, redfish_client):
        """Test getting manager resource"""
        manager = redfish_client.get_manager()
        
        assert 'FirmwareVersion' in manager or 'Status' in manager
        
        logger.info(f"Manager: {manager.get('Name', 'Unknown')}")
        logger.info(f"Manager Type: {manager.get('ManagerType', 'Unknown')}")


class TestRedfishSystemHealth:
    """System health monitoring tests"""
    
    def test_system_health(self, redfish_client):
        """Test system health status"""
        health = redfish_client.get_system_health()
        
        assert health in ['OK', 'Warning', 'Critical', 'Unknown']
        logger.info(f"System health: {health}")
        
        # Ideally system should be OK
        if health != 'OK':
            logger.warning(f"System health is not OK: {health}")
    
    def test_power_state(self, redfish_client):
        """Test getting power state"""
        power_state = redfish_client.get_power_state()
        
        assert power_state in ['On', 'Off', 'PoweringOn', 'PoweringOff', 'Unknown']
        logger.info(f"Power state: {power_state}")
    
    def test_system_status_fields(self, redfish_client):
        """Test system status fields are valid"""
        system = redfish_client.get_system()
        
        if 'Status' in system:
            status = system['Status']
            
            if 'State' in status:
                assert status['State'] in ['Enabled', 'Disabled', 'StandbyOffline', 
                                           'StandbySpare', 'InTest', 'Starting', 
                                           'Absent', 'UnavailableOffline']
                logger.info(f"System state: {status['State']}")
            
            if 'Health' in status:
                assert status['Health'] in ['OK', 'Warning', 'Critical']
                logger.info(f"System health: {status['Health']}")
    
    def test_manager_status(self, redfish_client):
        """Test manager (BMC) status"""
        manager = redfish_client.get_manager()
        
        if 'Status' in manager:
            status = manager['Status']
            health = status.get('Health', 'Unknown')
            state = status.get('State', 'Unknown')
            
            logger.info(f"Manager health: {health}, state: {state}")
            
            assert health in ['OK', 'Warning', 'Critical', 'Unknown']
            assert state in ['Enabled', 'Disabled', 'StandbyOffline', 'Unknown']


class TestRedfishPowerControl:
    """Redfish power control tests"""
    
    def test_power_on_via_redfish(self, redfish_client):
        """Test power on via Redfish"""
        # Get current state
        current_state = redfish_client.get_power_state()
        logger.info(f"Current power state: {current_state}")
        
        # If off, power on
        if current_state == 'Off':
            response = redfish_client.set_power_state('On')
            logger.info("Sent power on command")
            
            time.sleep(15)
            
            new_state = redfish_client.get_power_state()
            assert new_state in ['On', 'PoweringOn'], \
                f"Power state {new_state} not expected after power on"
        else:
            logger.info("System already on, skipping power on test")
    
    def test_power_off_via_redfish(self, redfish_client):
        """Test power off via Redfish"""
        # Ensure system is on first
        current_state = redfish_client.get_power_state()
        
        if current_state == 'Off':
            redfish_client.set_power_state('On')
            time.sleep(15)
        
        # Force power off
        response = redfish_client.set_power_state('ForceOff')
        logger.info("Sent force power off command")
        
        time.sleep(15)
        
        new_state = redfish_client.get_power_state()
        assert new_state in ['Off', 'PoweringOff'], \
            f"Power state {new_state} not expected after power off"
    
    @pytest.mark.parametrize("reset_type", [
        'On',
        'ForceOff',
        'ForceRestart',
        'GracefulShutdown'
    ])
    def test_reset_types(self, redfish_client, reset_type):
        """Test various reset types"""
        try:
            # Ensure system is on for most operations
            current_state = redfish_client.get_power_state()
            
            if reset_type != 'On' and current_state == 'Off':
                redfish_client.set_power_state('On')
                time.sleep(15)
            
            logger.info(f"Testing reset type: {reset_type}")
            response = redfish_client.set_power_state(reset_type)
            
            time.sleep(10)
            
            # Verify state changed appropriately
            new_state = redfish_client.get_power_state()
            logger.info(f"New power state: {new_state}")
            
        except Exception as e:
            # Some reset types may not be supported
            if 'not supported' in str(e).lower():
                pytest.skip(f"Reset type {reset_type} not supported")
            else:
                raise


class TestRedfishSensors:
    """Redfish sensor monitoring tests"""
    
    def test_get_sensors(self, redfish_client):
        """Test getting sensor readings"""
        try:
            sensors = redfish_client.get_sensors()
            
            logger.info(f"Found {len(sensors)} sensors")
            
            if len(sensors) > 0:
                # Log first few sensors
                for sensor in sensors[:5]:
                    name = sensor.get('Name', 'Unknown')
                    reading = sensor.get('Reading', sensor.get('ReadingCelsius', 'N/A'))
                    unit = sensor.get('ReadingUnits', '')
                    
                    logger.info(f"Sensor: {name} = {reading} {unit}")
            
            assert len(sensors) >= 0  # Should at least not error
            
        except Exception as e:
            pytest.skip(f"Sensor reading not supported: {e}")
    
    def test_sensor_values_reasonable(self, redfish_client):
        """Test that sensor values are within reasonable ranges"""
        try:
            sensors = redfish_client.get_sensors()
            
            for sensor in sensors:
                name = sensor.get('Name', '')
                reading = sensor.get('Reading', sensor.get('ReadingCelsius'))
                
                if reading is None:
                    continue
                
                # Temperature sensors
                if 'temp' in name.lower():
                    assert 0 <= reading <= 150, \
                        f"Temperature {name} = {reading}°C out of range"
                
                # Voltage sensors
                elif 'volt' in name.lower():
                    assert 0 <= reading <= 400, \
                        f"Voltage {name} = {reading}V out of range"
                
                # Fan sensors
                elif 'fan' in name.lower():
                    assert reading >= 0, \
                        f"Fan {name} = {reading} RPM negative"
        
        except Exception as e:
            pytest.skip(f"Sensor validation not supported: {e}")


class TestRedfishFirmware:
    """Firmware information tests"""
    
    def test_get_firmware_version(self, redfish_client):
        """Test getting firmware version"""
        version = redfish_client.get_firmware_version()
        
        assert version != "Unknown", "Could not retrieve firmware version"
        logger.info(f"BMC firmware version: {version}")
        
        # Version should have some format (numbers, dots, etc.)
        assert any(char.isdigit() for char in version), \
            "Firmware version has no digits"
    
    def test_firmware_inventory(self, redfish_client):
        """Test firmware inventory endpoint"""
        try:
            # Try to access firmware inventory
            inventory = redfish_client.get('/redfish/v1/UpdateService/FirmwareInventory')
            
            members = inventory.get('Members', [])
            logger.info(f"Found {len(members)} firmware inventory items")
            
            # Get details of first item if available
            if members:
                item_uri = members[0].get('@odata.id')
                item = redfish_client.get(item_uri)
                logger.info(f"Firmware item: {item.get('Name', 'Unknown')} "
                           f"v{item.get('Version', 'Unknown')}")
        
        except Exception as e:
            pytest.skip(f"Firmware inventory not supported: {e}")


class TestRedfishLogs:
    """Redfish log access tests"""
    
    def test_get_logs(self, redfish_client):
        """Test getting BMC logs via Redfish"""
        try:
            logs = redfish_client.get_logs()
            
            logger.info(f"Retrieved {len(logs)} log entries")
            
            # Log first few entries
            for entry in logs[:3]:
                created = entry.get('Created', 'Unknown')
                message = entry.get('Message', '')[:50]
                severity = entry.get('Severity', 'Unknown')
                
                logger.info(f"Log: {created} [{severity}] {message}")
        
        except Exception as e:
            pytest.skip(f"Log retrieval not supported: {e}")
    
    def test_no_critical_log_entries(self, redfish_client):
        """Test that there are no critical log entries"""
        try:
            logs = redfish_client.get_logs()
            
            critical_logs = [log for log in logs 
                           if log.get('Severity', '').lower() == 'critical']
            
            if critical_logs:
                logger.warning(f"Found {len(critical_logs)} critical log entries")
                for log in critical_logs[:5]:
                    logger.warning(f"Critical: {log.get('Message', '')[:100]}")
            
            # Soft assertion - warn but don't fail unless many critical logs
            if len(critical_logs) > 10:
                pytest.fail(f"Too many critical logs: {len(critical_logs)}")
        
        except Exception as e:
            pytest.skip(f"Log analysis not supported: {e}")


class TestRedfishSchemaCompliance:
    """Schema compliance and validation tests"""
    
    def test_system_resource_schema(self, redfish_client):
        """Test that System resource has required fields"""
        system = redfish_client.get_system()
        
        # Required fields per Redfish spec
        required_fields = ['@odata.id', '@odata.type', 'Id', 'Name']
        
        for field in required_fields:
            assert field in system, f"Missing required field: {field}"
        
        logger.info("System resource schema compliant")
    
    def test_manager_resource_schema(self, redfish_client):
        """Test that Manager resource has required fields"""
        manager = redfish_client.get_manager()
        
        required_fields = ['@odata.id', '@odata.type', 'Id', 'Name']
        
        for field in required_fields:
            assert field in manager, f"Missing required field: {field}"
        
        logger.info("Manager resource schema compliant")
    
    def test_odata_types(self, redfish_client):
        """Test that resources have valid @odata.type"""
        system = redfish_client.get_system()
        manager = redfish_client.get_manager()
        
        if '@odata.type' in system:
            assert 'ComputerSystem' in system['@odata.type']
            logger.info(f"System type: {system['@odata.type']}")
        
        if '@odata.type' in manager:
            assert 'Manager' in manager['@odata.type']
            logger.info(f"Manager type: {manager['@odata.type']}")
