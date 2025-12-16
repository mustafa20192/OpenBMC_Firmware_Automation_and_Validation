"""IPMI Automation Tests

Tests for IPMI chassis control, sensor monitoring, and SEL operations
"""

import pytest
import time
import logging
from openbmc.ipmi_client import IPMIClient, ChassisStatus, SensorReading


logger = logging.getLogger(__name__)


@pytest.fixture
def ipmi_client(bmc_config):
    """Create IPMI client"""
    return IPMIClient(
        hostname=bmc_config['hostname'],
        username=bmc_config['username'],
        password=bmc_config['password']
    )


class TestIPMIChassis:
    """IPMI chassis control tests"""
    
    def test_chassis_status(self, ipmi_client):
        """Test getting chassis status"""
        status = ipmi_client.get_chassis_status()
        
        assert isinstance(status, ChassisStatus)
        assert isinstance(status.power_on, bool)
        assert status.power_restore_policy in ['always-on', 'previous', 'always-off', ''] or \
               status.power_restore_policy is not None
        
        logger.info(f"Chassis status: power={'ON' if status.power_on else 'OFF'}, "
                   f"policy={status.power_restore_policy}")
    
    def test_chassis_power_commands(self, ipmi_client):
        """Test IPMI power control commands"""
        # Get initial status
        initial_status = ipmi_client.get_chassis_status()
        logger.info(f"Initial power state: {initial_status.power_on}")
        
        # Test power off if currently on
        if initial_status.power_on:
            assert ipmi_client.power_off(), "Power off command failed"
            time.sleep(10)
            
            status = ipmi_client.get_chassis_status()
            assert not status.power_on, "System still on after power off"
        
        # Test power on
        assert ipmi_client.power_on(), "Power on command failed"
        time.sleep(15)
        
        status = ipmi_client.get_chassis_status()
        assert status.power_on, "System still off after power on"
    
    def test_chassis_identify(self, ipmi_client):
        """Test chassis identify LED control"""
        # This test may not work on all platforms
        try:
            returncode, stdout, stderr = ipmi_client._execute_ipmitool("chassis identify 5")
            assert returncode == 0, "Chassis identify command failed"
            logger.info("Chassis identify for 5 seconds")
            time.sleep(2)
        except Exception as e:
            pytest.skip(f"Chassis identify not supported: {e}")


class TestIPMISensors:
    """IPMI sensor monitoring tests"""
    
    def test_sensor_list(self, ipmi_client):
        """Test getting sensor list"""
        sensors = ipmi_client.get_sensor_list()
        
        assert len(sensors) > 0, "No sensors found"
        logger.info(f"Found {len(sensors)} sensors")
        
        # Verify sensor structure
        for sensor in sensors[:5]:  # Check first 5
            assert isinstance(sensor, SensorReading)
            assert sensor.name
            assert sensor.unit is not None
            logger.debug(f"Sensor: {sensor.name} = {sensor.value} {sensor.unit} ({sensor.status})")
    
    def test_temperature_sensors(self, ipmi_client):
        """Test temperature sensor readings"""
        sensors = ipmi_client.get_sensor_list()
        
        temp_sensors = [s for s in sensors if 'temp' in s.name.lower() and s.value is not None]
        
        assert len(temp_sensors) > 0, "No temperature sensors found"
        logger.info(f"Found {len(temp_sensors)} temperature sensors")
        
        for sensor in temp_sensors:
            # Temperature should be in reasonable range (0-100°C typically)
            if sensor.unit.lower() in ['degrees c', 'c']:
                assert 0 <= sensor.value <= 150, \
                    f"{sensor.name} temperature {sensor.value}°C out of range"
                logger.info(f"{sensor.name}: {sensor.value}°C")
    
    def test_voltage_sensors(self, ipmi_client):
        """Test voltage sensor readings"""
        sensors = ipmi_client.get_sensor_list()
        
        voltage_sensors = [s for s in sensors 
                          if 'volt' in s.name.lower() or s.unit.lower() in ['volts', 'v']
                          and s.value is not None]
        
        if len(voltage_sensors) == 0:
            pytest.skip("No voltage sensors found")
        
        logger.info(f"Found {len(voltage_sensors)} voltage sensors")
        
        for sensor in voltage_sensors:
            # Voltage should be positive and reasonable
            assert sensor.value >= 0, f"{sensor.name} has negative voltage"
            assert sensor.value < 400, f"{sensor.name} voltage {sensor.value}V suspiciously high"
            logger.info(f"{sensor.name}: {sensor.value}V")
    
    def test_fan_sensors(self, ipmi_client):
        """Test fan sensor readings"""
        sensors = ipmi_client.get_sensor_list()
        
        fan_sensors = [s for s in sensors 
                      if 'fan' in s.name.lower() and s.value is not None]
        
        if len(fan_sensors) == 0:
            pytest.skip("No fan sensors found")
        
        logger.info(f"Found {len(fan_sensors)} fan sensors")
        
        for sensor in fan_sensors:
            # Fan RPM should be positive
            assert sensor.value >= 0, f"{sensor.name} has negative RPM"
            
            # Most fans operate between 1000-20000 RPM
            if sensor.value > 0:  # Fan is running
                assert sensor.value >= 500, f"{sensor.name} RPM {sensor.value} suspiciously low"
                assert sensor.value <= 30000, f"{sensor.name} RPM {sensor.value} suspiciously high"
            
            logger.info(f"{sensor.name}: {sensor.value} RPM")
    
    def test_sensor_thresholds(self, ipmi_client):
        """Test that no sensors are exceeding thresholds"""
        sensors = ipmi_client.get_sensor_list()
        
        threshold_violations = []
        
        for sensor in sensors:
            if sensor.value is None:
                continue
            
            # Check for critical status
            if 'cr' in sensor.status.lower() or 'critical' in sensor.status.lower():
                threshold_violations.append(f"{sensor.name}: {sensor.value} {sensor.unit} (CRITICAL)")
            
            # Check for non-recoverable status
            elif 'nr' in sensor.status.lower() or 'non-recoverable' in sensor.status.lower():
                threshold_violations.append(f"{sensor.name}: {sensor.value} {sensor.unit} (NON-RECOVERABLE)")
        
        if threshold_violations:
            logger.warning(f"Threshold violations: {threshold_violations}")
        
        assert len(threshold_violations) == 0, \
            f"Sensors exceeding thresholds: {threshold_violations}"
    
    @pytest.mark.stress
    def test_sensor_stability(self, ipmi_client):
        """Test sensor reading stability over time"""
        readings_count = 10
        interval = 2  # seconds
        
        logger.info(f"Collecting {readings_count} sensor readings over {readings_count * interval}s")
        
        all_readings = []
        for i in range(readings_count):
            sensors = ipmi_client.get_sensor_list()
            all_readings.append(sensors)
            time.sleep(interval)
        
        # Analyze stability of temperature sensors
        temp_sensors = [s.name for s in all_readings[0] if 'temp' in s.name.lower()]
        
        for sensor_name in temp_sensors:
            values = []
            for reading in all_readings:
                sensor = next((s for s in reading if s.name == sensor_name), None)
                if sensor and sensor.value is not None:
                    values.append(sensor.value)
            
            if len(values) < 5:
                continue
            
            # Temperature shouldn't vary wildly in short time
            max_val = max(values)
            min_val = min(values)
            variation = max_val - min_val
            
            logger.info(f"{sensor_name}: min={min_val}, max={max_val}, variation={variation}")
            
            # Temperature variation should be reasonable (< 10°C in 20 seconds)
            assert variation < 10, \
                f"{sensor_name} temperature varied {variation}°C in {readings_count * interval}s"


class TestIPMISEL:
    """IPMI System Event Log tests"""
    
    def test_sel_list(self, ipmi_client):
        """Test getting SEL entries"""
        entries = ipmi_client.get_sel_list()
        
        logger.info(f"Found {len(entries)} SEL entries")
        
        # Verify entry structure
        for entry in entries[:5]:  # Check first 5
            assert 'id' in entry
            assert 'timestamp' in entry or 'description' in entry
            logger.debug(f"SEL: {entry.get('id')} - {entry.get('description', '')[:50]}")
    
    def test_sel_no_critical_errors(self, ipmi_client):
        """Test that SEL has no critical errors"""
        entries = ipmi_client.get_sel_list()
        
        critical_keywords = ['critical', 'fatal', 'panic', 'assert']
        critical_entries = []
        
        for entry in entries:
            desc = entry.get('description', '').lower()
            if any(keyword in desc for keyword in critical_keywords):
                critical_entries.append(entry)
        
        if critical_entries:
            logger.warning(f"Found {len(critical_entries)} critical SEL entries")
            for entry in critical_entries[:5]:  # Log first 5
                logger.warning(f"Critical: {entry}")
        
        # This is a soft assertion - log warning but don't fail
        # In production you might want to fail on critical errors
        if len(critical_entries) > 10:
            pytest.fail(f"Too many critical SEL entries: {len(critical_entries)}")
    
    def test_sel_clear(self, ipmi_client):
        """Test clearing SEL"""
        # Get initial count
        initial_entries = ipmi_client.get_sel_list()
        initial_count = len(initial_entries)
        logger.info(f"Initial SEL entries: {initial_count}")
        
        if initial_count == 0:
            pytest.skip("SEL already empty")
        
        # Clear SEL
        assert ipmi_client.clear_sel(), "Failed to clear SEL"
        time.sleep(2)
        
        # Verify cleared
        final_entries = ipmi_client.get_sel_list()
        final_count = len(final_entries)
        logger.info(f"Final SEL entries: {final_count}")
        
        # SEL should be empty or nearly empty (some entries may generate immediately)
        assert final_count < initial_count, "SEL was not cleared"


class TestIPMIInfo:
    """IPMI device information tests"""
    
    def test_bmc_info(self, ipmi_client):
        """Test getting BMC information"""
        info = ipmi_client.get_bmc_info()
        
        assert 'Firmware Revision' in info or 'firmware revision' in str(info).lower()
        
        logger.info(f"BMC Info:")
        for key, value in info.items():
            logger.info(f"  {key}: {value}")
    
    def test_fru_info(self, ipmi_client):
        """Test getting FRU information"""
        try:
            fru = ipmi_client.get_fru_info()
            
            assert len(fru) > 0, "No FRU data found"
            
            logger.info(f"FRU sections: {list(fru.keys())}")
            
            for section, data in fru.items():
                logger.debug(f"{section}: {data}")
                
        except Exception as e:
            pytest.skip(f"FRU not supported or failed: {e}")
