"""Redfish API Client for OpenBMC

This module provides Redfish REST API interactions for modern BMC
management including system health, sensors, and firmware updates.
"""

import logging
import time
from typing import Dict, List, Optional, Any
import requests
from requests.auth import HTTPBasicAuth
from urllib3.exceptions import InsecureRequestWarning


# Suppress InsecureRequestWarning for self-signed certs
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

logger = logging.getLogger(__name__)


class RedfishClient:
    """Redfish API client for BMC operations"""
    
    def __init__(self, hostname: str, username: str, password: str,
                 port: int = 443, verify_ssl: bool = False):
        """
        Initialize Redfish client
        
        Args:
            hostname: BMC IP address or hostname
            username: Redfish username
            password: Redfish password
            port: HTTPS port (default: 443)
            verify_ssl: Verify SSL certificates (default: False for self-signed)
        """
        self.hostname = hostname
        self.username = username
        self.password = password
        self.port = port
        self.verify_ssl = verify_ssl
        self.base_url = f"https://{hostname}:{port}"
        self.session = requests.Session()
        self.session.auth = HTTPBasicAuth(username, password)
        self.session.verify = verify_ssl
        
        # Set common headers
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
        
    def get(self, endpoint: str, timeout: int = 30) -> Dict:
        """
        Send GET request to Redfish API
        
        Args:
            endpoint: API endpoint (e.g., '/redfish/v1/Systems')
            timeout: Request timeout in seconds
            
        Returns:
            Response JSON as dictionary
        """
        url = f"{self.base_url}{endpoint}"
        logger.debug(f"GET {url}")
        
        try:
            response = self.session.get(url, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"GET request failed for {endpoint}: {e}")
            raise
    
    def post(self, endpoint: str, data: Dict, timeout: int = 30) -> Dict:
        """
        Send POST request to Redfish API
        
        Args:
            endpoint: API endpoint
            data: JSON data to send
            timeout: Request timeout in seconds
            
        Returns:
            Response JSON as dictionary
        """
        url = f"{self.base_url}{endpoint}"
        logger.debug(f"POST {url}")
        
        try:
            response = self.session.post(url, json=data, timeout=timeout)
            response.raise_for_status()
            
            # Some POST requests may return 204 No Content
            if response.status_code == 204:
                return {}
                
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"POST request failed for {endpoint}: {e}")
            raise
    
    def patch(self, endpoint: str, data: Dict, timeout: int = 30) -> Dict:
        """
        Send PATCH request to Redfish API
        
        Args:
            endpoint: API endpoint
            data: JSON data to send
            timeout: Request timeout in seconds
            
        Returns:
            Response JSON as dictionary
        """
        url = f"{self.base_url}{endpoint}"
        logger.debug(f"PATCH {url}")
        
        try:
            response = self.session.patch(url, json=data, timeout=timeout)
            response.raise_for_status()
            
            if response.status_code == 204:
                return {}
                
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"PATCH request failed for {endpoint}: {e}")
            raise
    
    def delete(self, endpoint: str, timeout: int = 30) -> Dict:
        """
        Send DELETE request to Redfish API
        
        Args:
            endpoint: API endpoint
            timeout: Request timeout in seconds
            
        Returns:
            Response JSON as dictionary
        """
        url = f"{self.base_url}{endpoint}"
        logger.debug(f"DELETE {url}")
        
        try:
            response = self.session.delete(url, timeout=timeout)
            response.raise_for_status()
            
            if response.status_code == 204:
                return {}
                
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"DELETE request failed for {endpoint}: {e}")
            raise
    
    def get_service_root(self) -> Dict:
        """Get Redfish service root"""
        return self.get("/redfish/v1/")
    
    def get_systems(self) -> List[str]:
        """
        Get list of system resource URIs
        
        Returns:
            List of system URIs
        """
        response = self.get("/redfish/v1/Systems")
        members = response.get("Members", [])
        return [member.get("@odata.id") for member in members]
    
    def get_system(self, system_id: str = "system") -> Dict:
        """
        Get system information
        
        Args:
            system_id: System identifier (default: 'system')
            
        Returns:
            System resource dictionary
        """
        return self.get(f"/redfish/v1/Systems/{system_id}")
    
    def get_system_health(self, system_id: str = "system") -> str:
        """
        Get system health status
        
        Args:
            system_id: System identifier
            
        Returns:
            Health status string (OK, Warning, Critical)
        """
        system = self.get_system(system_id)
        status = system.get("Status", {})
        health = status.get("Health", "Unknown")
        logger.info(f"System health: {health}")
        return health
    
    def get_power_state(self, system_id: str = "system") -> str:
        """
        Get system power state
        
        Args:
            system_id: System identifier
            
        Returns:
            Power state string (On, Off, PoweringOn, PoweringOff)
        """
        system = self.get_system(system_id)
        power_state = system.get("PowerState", "Unknown")
        logger.info(f"Power state: {power_state}")
        return power_state
    
    def set_power_state(self, action: str, system_id: str = "system") -> Dict:
        """
        Set system power state
        
        Args:
            action: Power action (On, ForceOff, GracefulShutdown, ForceRestart, etc.)
            system_id: System identifier
            
        Returns:
            Response dictionary
        """
        endpoint = f"/redfish/v1/Systems/{system_id}/Actions/ComputerSystem.Reset"
        data = {"ResetType": action}
        logger.info(f"Setting power state: {action}")
        return self.post(endpoint, data)
    
    def get_sensors(self, system_id: str = "system") -> List[Dict]:
        """
        Get all sensor readings
        
        Args:
            system_id: System identifier
            
        Returns:
            List of sensor dictionaries
        """
        # Try Sensors collection
        try:
            sensors_uri = f"/redfish/v1/Chassis/{system_id}/Sensors"
            response = self.get(sensors_uri)
            members = response.get("Members", [])
            
            sensors = []
            for member in members:
                sensor_uri = member.get("@odata.id")
                if sensor_uri:
                    sensor = self.get(sensor_uri)
                    sensors.append(sensor)
            
            logger.info(f"Retrieved {len(sensors)} sensors")
            return sensors
            
        except Exception as e:
            logger.warning(f"Failed to get sensors from Sensors collection: {e}")
            
            # Fallback to Thermal and Power endpoints
            sensors = []
            
            try:
                thermal = self.get(f"/redfish/v1/Chassis/{system_id}/Thermal")
                sensors.extend(thermal.get("Temperatures", []))
                sensors.extend(thermal.get("Fans", []))
            except Exception as e:
                logger.warning(f"Failed to get thermal data: {e}")
            
            try:
                power = self.get(f"/redfish/v1/Chassis/{system_id}/Power")
                sensors.extend(power.get("Voltages", []))
                sensors.extend(power.get("PowerSupplies", []))
            except Exception as e:
                logger.warning(f"Failed to get power data: {e}")
            
            logger.info(f"Retrieved {len(sensors)} sensors from Thermal/Power")
            return sensors
    
    def get_managers(self) -> List[str]:
        """
        Get list of manager (BMC) resource URIs
        
        Returns:
            List of manager URIs
        """
        response = self.get("/redfish/v1/Managers")
        members = response.get("Members", [])
        return [member.get("@odata.id") for member in members]
    
    def get_manager(self, manager_id: str = "bmc") -> Dict:
        """
        Get BMC manager information
        
        Args:
            manager_id: Manager identifier (default: 'bmc')
            
        Returns:
            Manager resource dictionary
        """
        return self.get(f"/redfish/v1/Managers/{manager_id}")
    
    def get_firmware_version(self, manager_id: str = "bmc") -> str:
        """
        Get BMC firmware version
        
        Args:
            manager_id: Manager identifier
            
        Returns:
            Firmware version string
        """
        manager = self.get_manager(manager_id)
        version = manager.get("FirmwareVersion", "Unknown")
        logger.info(f"BMC firmware version: {version}")
        return version
    
    def update_firmware(self, image_uri: str, manager_id: str = "bmc") -> Dict:
        """
        Initiate firmware update
        
        Args:
            image_uri: URI of firmware image
            manager_id: Manager identifier
            
        Returns:
            Response dictionary with task information
        """
        endpoint = f"/redfish/v1/Managers/{manager_id}/Actions/Manager.Update"
        data = {
            "ImageURI": image_uri,
            "TransferProtocol": "HTTP"
        }
        logger.info(f"Initiating firmware update from {image_uri}")
        return self.post(endpoint, data)
    
    def get_logs(self, manager_id: str = "bmc") -> List[Dict]:
        """
        Get BMC log entries
        
        Args:
            manager_id: Manager identifier
            
        Returns:
            List of log entry dictionaries
        """
        try:
            log_service_uri = f"/redfish/v1/Managers/{manager_id}/LogServices"
            log_services = self.get(log_service_uri)
            
            all_entries = []
            for service in log_services.get("Members", []):
                service_uri = service.get("@odata.id")
                entries_uri = f"{service_uri}/Entries"
                
                try:
                    entries = self.get(entries_uri)
                    for entry in entries.get("Members", []):
                        entry_uri = entry.get("@odata.id")
                        entry_data = self.get(entry_uri)
                        all_entries.append(entry_data)
                except Exception as e:
                    logger.warning(f"Failed to get entries from {entries_uri}: {e}")
            
            logger.info(f"Retrieved {len(all_entries)} log entries")
            return all_entries
            
        except Exception as e:
            logger.error(f"Failed to get logs: {e}")
            return []
    
    def clear_logs(self, manager_id: str = "bmc") -> bool:
        """
        Clear BMC logs
        
        Args:
            manager_id: Manager identifier
            
        Returns:
            True if successful
        """
        try:
            log_service_uri = f"/redfish/v1/Managers/{manager_id}/LogServices/Log1"
            endpoint = f"{log_service_uri}/Actions/LogService.ClearLog"
            self.post(endpoint, {})
            logger.info("Successfully cleared logs")
            return True
        except Exception as e:
            logger.error(f"Failed to clear logs: {e}")
            return False
    
    def get_task_status(self, task_uri: str) -> Dict:
        """
        Get task status
        
        Args:
            task_uri: Task resource URI
            
        Returns:
            Task status dictionary
        """
        return self.get(task_uri)
    
    def wait_for_task(self, task_uri: str, timeout: int = 600, 
                      poll_interval: int = 5) -> Dict:
        """
        Wait for task completion
        
        Args:
            task_uri: Task resource URI
            timeout: Maximum wait time in seconds
            poll_interval: Polling interval in seconds
            
        Returns:
            Final task status dictionary
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            task = self.get_task_status(task_uri)
            state = task.get("TaskState", "Unknown")
            
            logger.info(f"Task state: {state}")
            
            if state in ["Completed", "Exception", "Killed", "Cancelled"]:
                return task
            
            time.sleep(poll_interval)
        
        raise TimeoutError(f"Task {task_uri} did not complete within {timeout} seconds")
