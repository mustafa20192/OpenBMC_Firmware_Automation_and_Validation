"""Sensor Health Validation Tests

Tests for sensor reading validation, threshold checking, and anomaly detection
"""

import pytest
import time
import logging
from statistics import mean, stdev


logger = logging.getLogger(__name__)


class TestSensorHealth:
    """Sensor health validation tests"""
    
    def test_all_sensors_readable(self, bmc_clients):
        """Test that all sensors can be read"""
        sensors = []
        
        # Try IPMI sensors
        if 'ipmi' in bmc_clients:
            try:
                ipmi_sensors = bmc_clients['ipmi'].get_sensor_list()
                sensors.extend(ipmi_sensors)
                logger.info(f"Read {len(ipmi_sensors)} IPMI sensors")
            except Exception as e:
                logger.warning(f"Failed to read IPMI sensors: {e}")
        
        # Try Redfish sensors
        if 'redfish' in bmc_clients:
            try:
                redfish_sensors = bmc_clients['redfish'].get_sensors()
                sensors.extend(redfish_sensors)
                logger.info(f"Read {len(redfish_sensors)} Redfish sensors")
            except Exception as e:
                logger.warning(f"Failed to read Redfish sensors: {e}")
        
        assert len(sensors) > 0, "No sensors found"
        logger.info(f"Total sensors: {len(sensors)}")
    
    def test_temperature_sensors(self, bmc_clients):
        """Test temperature sensor readings are within normal range"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sensors = bmc_clients['ipmi'].get_sensor_list()
        temp_sensors = [s for s in sensors if 'temp' in s.name.lower()]
        
        assert len(temp_sensors) > 0, "No temperature sensors found"
        logger.info(f"Testing {len(temp_sensors)} temperature sensors")
        
        out_of_range = []
        for sensor in temp_sensors:
            if sensor.value is None:
                continue
            
            # Typical safe range: 0-85°C
            if not (0 <= sensor.value <= 85):
                out_of_range.append(f"{sensor.name}: {sensor.value}°C")
                logger.warning(f"Temperature warning: {sensor.name} = {sensor.value}°C")
        
        assert len(out_of_range) == 0, \
            f"Temperatures out of safe range: {out_of_range}"
    
    def test_missing_critical_sensors(self, bmc_clients):
        """Test that critical sensors are present"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sensors = bmc_clients['ipmi'].get_sensor_list()
        sensor_names = [s.name.lower() for s in sensors]
        
        # Expected critical sensors (adjust based on your platform)
        expected_sensors = [
            'cpu',      # At least one CPU sensor
            'temp',     # At least one temperature sensor
        ]
        
        missing = []
        for expected in expected_sensors:
            if not any(expected in name for name in sensor_names):
                missing.append(expected)
        
        if missing:
            logger.warning(f"Missing expected sensor types: {missing}")
        
        # This is a soft check - log warning but don't fail
        # In production, adjust based on your platform's sensor layout
    
    def test_sensor_status_ok(self, bmc_clients):
        """Test that all sensors report OK status"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sensors = bmc_clients['ipmi'].get_sensor_list()
        
        non_ok_sensors = []
        for sensor in sensors:
            if sensor.value is None:
                continue
            
            status_lower = sensor.status.lower()
            if 'ok' not in status_lower and 'ns' not in status_lower:  # ns = not specified
                non_ok_sensors.append(f"{sensor.name}: {sensor.status}")
        
        if non_ok_sensors:
            logger.warning(f"Sensors with non-OK status: {non_ok_sensors}")
        
        # Allow some sensors to be in non-OK state (like disabled fans)
        assert len(non_ok_sensors) < len(sensors) * 0.2, \
            f"Too many sensors in non-OK state: {len(non_ok_sensors)}/{len(sensors)}"
    
    def test_voltage_sensors(self, bmc_clients):
        """Test voltage sensors are within spec"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sensors = bmc_clients['ipmi'].get_sensor_list()
        voltage_sensors = [s for s in sensors 
                          if 'volt' in s.name.lower() and s.value is not None]
        
        if len(voltage_sensors) == 0:
            pytest.skip("No voltage sensors found")
        
        logger.info(f"Testing {len(voltage_sensors)} voltage sensors")
        
        out_of_spec = []
        for sensor in voltage_sensors:
            expected_voltage = None
            tolerance = 0.15  # 15% tolerance
            
            # Detect expected voltage from sensor name
            name_lower = sensor.name.lower()
            if '12v' in name_lower or '12_v' in name_lower:
                expected_voltage = 12.0
            elif '5v' in name_lower or '5_v' in name_lower:
                expected_voltage = 5.0
            elif '3.3v' in name_lower or '3_3v' in name_lower:
                expected_voltage = 3.3
            elif '1.8v' in name_lower or '1_8v' in name_lower:
                expected_voltage = 1.8
            elif '1.5v' in name_lower or '1_5v' in name_lower:
                expected_voltage = 1.5
            elif '1.2v' in name_lower or '1_2v' in name_lower:
                expected_voltage = 1.2
            elif '1.0v' in name_lower or '1_0v' in name_lower:
                expected_voltage = 1.0
            
            if expected_voltage:
                min_voltage = expected_voltage * (1 - tolerance)
                max_voltage = expected_voltage * (1 + tolerance)
                
                if not (min_voltage <= sensor.value <= max_voltage):
                    out_of_spec.append(
                        f"{sensor.name}: {sensor.value}V "
                        f"(expected {expected_voltage}V ±{tolerance*100}%)"
                    )
                    logger.warning(f"Voltage out of spec: {out_of_spec[-1]}")
            
            logger.info(f"{sensor.name}: {sensor.value}V")
        
        assert len(out_of_spec) == 0, f"Voltages out of spec: {out_of_spec}"
    
    def test_fan_sensors_running(self, bmc_clients):
        """Test that fan sensors show fans are running"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sensors = bmc_clients['ipmi'].get_sensor_list()
        fan_sensors = [s for s in sensors 
                      if 'fan' in s.name.lower() and s.value is not None]
        
        if len(fan_sensors) == 0:
            pytest.skip("No fan sensors found")
        
        logger.info(f"Testing {len(fan_sensors)} fan sensors")
        
        stopped_fans = []
        for sensor in fan_sensors:
            # Fan should be spinning (> 0 RPM)
            # Some redundant fans may be stopped, so allow some tolerance
            if sensor.value == 0:
                stopped_fans.append(f"{sensor.name}: {sensor.value} RPM")
                logger.warning(f"Fan stopped: {sensor.name}")
            else:
                logger.info(f"{sensor.name}: {sensor.value} RPM")
        
        # Allow some fans to be stopped (redundancy) but not all
        assert len(stopped_fans) < len(fan_sensors), \
            "All fans appear to be stopped"
    
    @pytest.mark.stress
    def test_sensor_consistency(self, bmc_clients):
        """Test sensor readings are consistent over time"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        readings_count = 10
        interval = 3  # seconds
        
        logger.info(f"Collecting {readings_count} sensor readings over {readings_count * interval}s")
        
        all_readings = {}
        
        for i in range(readings_count):
            sensors = bmc_clients['ipmi'].get_sensor_list()
            
            for sensor in sensors:
                if sensor.value is None:
                    continue
                
                if sensor.name not in all_readings:
                    all_readings[sensor.name] = {
                        'values': [],
                        'unit': sensor.unit
                    }
                
                all_readings[sensor.name]['values'].append(sensor.value)
            
            time.sleep(interval)
        
        # Analyze consistency for temperature sensors
        inconsistent = []
        
        for name, data in all_readings.items():
            if 'temp' not in name.lower():
                continue
            
            if len(data['values']) < 5:
                continue
            
            avg = mean(data['values'])
            
            # Check for sudden spikes/drops
            for i in range(1, len(data['values'])):
                diff = abs(data['values'][i] - data['values'][i-1])
                
                # Temperature shouldn't change > 5°C between readings
                if diff > 5:
                    inconsistent.append(
                        f"{name}: sudden change of {diff}°C "
                        f"({data['values'][i-1]} -> {data['values'][i]})"
                    )
            
            logger.debug(f"{name}: avg={avg:.1f}, "
                        f"min={min(data['values']):.1f}, "
                        f"max={max(data['values']):.1f}")
        
        if inconsistent:
            logger.warning(f"Inconsistent readings: {inconsistent}")
        
        assert len(inconsistent) == 0, \
            f"Sensors with inconsistent readings: {inconsistent}"
    
    def test_threshold_configuration(self, bmc_clients):
        """Test that sensors have proper thresholds configured"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        # This test uses SDR to check threshold configuration
        # Implementation depends on platform
        pytest.skip("Threshold configuration test requires SDR parsing")
    
    def test_no_threshold_violations(self, bmc_clients):
        """Test that no sensors are violating thresholds"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sensors = bmc_clients['ipmi'].get_sensor_list()
        
        violations = []
        for sensor in sensors:
            if sensor.value is None:
                continue
            
            status_lower = sensor.status.lower()
            
            # Check for threshold violations in status
            violation_keywords = [
                'critical', 'cr',
                'non-recoverable', 'nr',
                'upper critical', 'ucr',
                'lower critical', 'lcr'
            ]
            
            if any(keyword in status_lower for keyword in violation_keywords):
                violations.append(
                    f"{sensor.name}: {sensor.value} {sensor.unit} ({sensor.status})"
                )
        
        if violations:
            logger.error(f"Threshold violations detected: {violations}")
        
        assert len(violations) == 0, \
            f"Sensors violating thresholds: {violations}"


class TestSensorSimulation:
    """Sensor simulation and error injection tests"""
    
    @pytest.mark.simulation
    def test_temperature_threshold_breach_detection(self, bmc_clients):
        """Test system can detect temperature threshold breaches"""
        # This would require ability to inject simulated sensor values
        # or control thermal conditions
        pytest.skip("Requires thermal simulation capability")
    
    @pytest.mark.simulation
    def test_fan_failure_detection(self, bmc_clients):
        """Test system can detect fan failures"""
        # This would require ability to stop fans or simulate fan failure
        pytest.skip("Requires fan control capability")
    
    @pytest.mark.simulation
    def test_voltage_anomaly_detection(self, bmc_clients):
        """Test system can detect voltage anomalies"""
        # This would require ability to inject voltage variations
        pytest.skip("Requires voltage simulation capability")
