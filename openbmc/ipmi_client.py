"""IPMI Client for OpenBMC automation

This module provides IPMI command execution and response parsing
for BMC power control, sensor monitoring, and SEL management.
"""

import subprocess
import logging
import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


logger = logging.getLogger(__name__)


@dataclass
class ChassisStatus:
    """Chassis status information"""
    power_on: bool
    power_overload: bool
    power_interlock: bool
    power_fault: bool
    power_control_fault: bool
    power_restore_policy: str
    last_power_event: str
    chassis_intrusion: str
    front_panel_lockout: bool
    drive_fault: bool
    cooling_fault: bool


@dataclass
class SensorReading:
    """Sensor reading data"""
    name: str
    value: Optional[float]
    unit: str
    status: str
    lower_non_recoverable: Optional[float] = None
    lower_critical: Optional[float] = None
    lower_non_critical: Optional[float] = None
    upper_non_critical: Optional[float] = None
    upper_critical: Optional[float] = None
    upper_non_recoverable: Optional[float] = None


class IPMIClient:
    """IPMI client for BMC operations"""
    
    def __init__(self, hostname: str, username: str, password: str, 
                 interface: str = "lanplus"):
        """
        Initialize IPMI client
        
        Args:
            hostname: BMC IP address or hostname
            username: IPMI username
            password: IPMI password
            interface: IPMI interface type (default: lanplus)
        """
        self.hostname = hostname
        self.username = username
        self.password = password
        self.interface = interface
        
    def _execute_ipmitool(self, command: str) -> Tuple[int, str, str]:
        """
        Execute ipmitool command
        
        Args:
            command: IPMI command to execute
            
        Returns:
            Tuple of (return_code, stdout, stderr)
        """
        cmd = [
            "ipmitool",
            "-I", self.interface,
            "-H", self.hostname,
            "-U", self.username,
            "-P", self.password
        ] + command.split()
        
        logger.debug(f"Executing: {' '.join(cmd[:7])} [credentials hidden]")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            logger.debug(f"Return code: {result.returncode}")
            if result.stdout:
                logger.debug(f"stdout: {result.stdout[:200]}")
            if result.stderr:
                logger.debug(f"stderr: {result.stderr[:200]}")
                
            return result.returncode, result.stdout, result.stderr
            
        except subprocess.TimeoutExpired:
            logger.error(f"IPMI command timed out: {command}")
            raise
        except Exception as e:
            logger.error(f"Error executing IPMI command: {e}")
            raise
    
    def get_chassis_status(self) -> ChassisStatus:
        """
        Get chassis status
        
        Returns:
            ChassisStatus object with current chassis state
        """
        returncode, stdout, stderr = self._execute_ipmitool("chassis status")
        
        if returncode != 0:
            raise RuntimeError(f"Failed to get chassis status: {stderr}")
        
        # Parse chassis status output
        power_on = "System Power         : on" in stdout
        
        status = ChassisStatus(
            power_on=power_on,
            power_overload="Power Overload       : true" in stdout,
            power_interlock="Power Interlock      : active" in stdout,
            power_fault="Power Fault          : true" in stdout,
            power_control_fault="Power Control Fault  : true" in stdout,
            power_restore_policy=self._extract_field(stdout, "Power Restore Policy"),
            last_power_event=self._extract_field(stdout, "Last Power Event"),
            chassis_intrusion=self._extract_field(stdout, "Chassis Intrusion"),
            front_panel_lockout="Front-Panel Lockout  : active" in stdout,
            drive_fault="Drive Fault          : true" in stdout,
            cooling_fault="Cooling/Fan Fault    : true" in stdout
        )
        
        logger.info(f"Chassis power state: {'ON' if power_on else 'OFF'}")
        return status
    
    def power_on(self) -> bool:
        """Power on the system"""
        logger.info("Sending power on command")
        returncode, stdout, stderr = self._execute_ipmitool("chassis power on")
        return returncode == 0
    
    def power_off(self) -> bool:
        """Power off the system"""
        logger.info("Sending power off command")
        returncode, stdout, stderr = self._execute_ipmitool("chassis power off")
        return returncode == 0
    
    def power_cycle(self) -> bool:
        """Power cycle the system"""
        logger.info("Sending power cycle command")
        returncode, stdout, stderr = self._execute_ipmitool("chassis power cycle")
        return returncode == 0
    
    def power_reset(self) -> bool:
        """Hard reset the system"""
        logger.info("Sending power reset command")
        returncode, stdout, stderr = self._execute_ipmitool("chassis power reset")
        return returncode == 0
    
    def power_soft(self) -> bool:
        """Soft shutdown via ACPI"""
        logger.info("Sending soft power command")
        returncode, stdout, stderr = self._execute_ipmitool("chassis power soft")
        return returncode == 0
    
    def get_sensor_list(self) -> List[SensorReading]:
        """
        Get all sensor readings
        
        Returns:
            List of SensorReading objects
        """
        returncode, stdout, stderr = self._execute_ipmitool("sensor list")
        
        if returncode != 0:
            raise RuntimeError(f"Failed to get sensor list: {stderr}")
        
        sensors = []
        for line in stdout.strip().split('\n'):
            if not line.strip():
                continue
                
            parts = [p.strip() for p in line.split('|')]
            if len(parts) < 3:
                continue
            
            name = parts[0]
            value_str = parts[1]
            unit = parts[2] if len(parts) > 2 else ""
            status = parts[3] if len(parts) > 3 else "ok"
            
            # Parse value
            value = None
            try:
                if value_str and value_str.lower() not in ['na', 'disabled', '0x00']:
                    value = float(value_str)
            except ValueError:
                pass
            
            sensor = SensorReading(
                name=name,
                value=value,
                unit=unit,
                status=status
            )
            sensors.append(sensor)
        
        logger.info(f"Retrieved {len(sensors)} sensor readings")
        return sensors
    
    def get_sel_list(self) -> List[Dict]:
        """
        Get System Event Log entries
        
        Returns:
            List of SEL entries as dictionaries
        """
        returncode, stdout, stderr = self._execute_ipmitool("sel list")
        
        if returncode != 0:
            raise RuntimeError(f"Failed to get SEL list: {stderr}")
        
        entries = []
        for line in stdout.strip().split('\n'):
            if not line.strip():
                continue
            
            # Parse SEL entry (format varies by implementation)
            parts = line.split('|')
            if len(parts) >= 3:
                entry = {
                    'id': parts[0].strip(),
                    'timestamp': parts[1].strip(),
                    'description': '|'.join(parts[2:]).strip()
                }
                entries.append(entry)
        
        logger.info(f"Retrieved {len(entries)} SEL entries")
        return entries
    
    def clear_sel(self) -> bool:
        """Clear System Event Log"""
        logger.info("Clearing SEL")
        returncode, stdout, stderr = self._execute_ipmitool("sel clear")
        return returncode == 0
    
    def get_bmc_info(self) -> Dict[str, str]:
        """
        Get BMC device information
        
        Returns:
            Dictionary with BMC info
        """
        returncode, stdout, stderr = self._execute_ipmitool("bmc info")
        
        if returncode != 0:
            raise RuntimeError(f"Failed to get BMC info: {stderr}")
        
        info = {}
        for line in stdout.strip().split('\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                info[key.strip()] = value.strip()
        
        logger.info(f"Retrieved BMC info: {info.get('Firmware Revision', 'unknown')}")
        return info
    
    def get_fru_info(self) -> Dict:
        """
        Get Field Replaceable Unit information
        
        Returns:
            Dictionary with FRU data
        """
        returncode, stdout, stderr = self._execute_ipmitool("fru print")
        
        if returncode != 0:
            raise RuntimeError(f"Failed to get FRU info: {stderr}")
        
        fru = {}
        current_section = None
        
        for line in stdout.strip().split('\n'):
            line = line.strip()
            if not line:
                continue
                
            if line.endswith(':') and not ' : ' in line:
                current_section = line[:-1]
                fru[current_section] = {}
            elif ' : ' in line and current_section:
                key, value = line.split(' : ', 1)
                fru[current_section][key.strip()] = value.strip()
        
        return fru
    
    @staticmethod
    def _extract_field(text: str, field: str) -> str:
        """Extract field value from IPMI output"""
        pattern = f"{field}\\s*:\\s*(.+)"
        match = re.search(pattern, text)
        return match.group(1).strip() if match else ""
