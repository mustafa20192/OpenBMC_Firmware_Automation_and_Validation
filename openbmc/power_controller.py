"""Power Controller for OpenBMC systems

This module provides high-level power control operations with
verification, retry logic, and state management.
"""

import time
import logging
from typing import Optional
from enum import Enum


logger = logging.getLogger(__name__)


class PowerState(Enum):
    """System power states"""
    ON = "on"
    OFF = "off"
    UNKNOWN = "unknown"


class PowerController:
    """High-level power control with verification"""
    
    def __init__(self, ipmi_client=None, redfish_client=None, ssh_client=None):
        """
        Initialize power controller
        
        Args:
            ipmi_client: IPMIClient instance
            redfish_client: RedfishClient instance
            ssh_client: SSHClient instance
            
        Note: At least one client must be provided
        """
        if not any([ipmi_client, redfish_client, ssh_client]):
            raise ValueError("At least one client (IPMI, Redfish, or SSH) must be provided")
        
        self.ipmi = ipmi_client
        self.redfish = redfish_client
        self.ssh = ssh_client
        
    def get_power_state(self, method: str = "auto") -> PowerState:
        """
        Get current power state
        
        Args:
            method: Method to use ('ipmi', 'redfish', 'ssh', or 'auto')
            
        Returns:
            Current PowerState
        """
        if method == "auto":
            # Try methods in order of preference
            if self.ipmi:
                method = "ipmi"
            elif self.redfish:
                method = "redfish"
            elif self.ssh:
                method = "ssh"
        
        try:
            if method == "ipmi" and self.ipmi:
                status = self.ipmi.get_chassis_status()
                return PowerState.ON if status.power_on else PowerState.OFF
                
            elif method == "redfish" and self.redfish:
                state = self.redfish.get_power_state()
                if state == "On":
                    return PowerState.ON
                elif state == "Off":
                    return PowerState.OFF
                    
            elif method == "ssh" and self.ssh:
                # Check systemd state
                rc, stdout, stderr = self.ssh.execute_command(
                    "systemctl is-active obmc-host-state@0.target"
                )
                if rc == 0 and "active" in stdout:
                    return PowerState.ON
                else:
                    return PowerState.OFF
            
        except Exception as e:
            logger.error(f"Error getting power state via {method}: {e}")
        
        return PowerState.UNKNOWN
    
    def power_on(self, method: str = "auto", verify: bool = True, 
                 timeout: int = 120) -> bool:
        """
        Power on the system
        
        Args:
            method: Method to use ('ipmi', 'redfish', 'ssh', or 'auto')
            verify: Verify power state after operation
            timeout: Verification timeout in seconds
            
        Returns:
            True if successful, False otherwise
        """
        logger.info("Powering on system")
        
        # Check if already on
        current_state = self.get_power_state(method)
        if current_state == PowerState.ON:
            logger.info("System is already powered on")
            return True
        
        success = False
        
        if method == "auto":
            if self.ipmi:
                method = "ipmi"
            elif self.redfish:
                method = "redfish"
            elif self.ssh:
                method = "ssh"
        
        try:
            if method == "ipmi" and self.ipmi:
                success = self.ipmi.power_on()
                
            elif method == "redfish" and self.redfish:
                self.redfish.set_power_state("On")
                success = True
                
            elif method == "ssh" and self.ssh:
                rc, stdout, stderr = self.ssh.execute_command(
                    "obmcutil poweron"
                )
                success = rc == 0
            
            if not success:
                logger.error("Power on command failed")
                return False
            
            if verify:
                return self._verify_power_state(PowerState.ON, timeout, method)
            
            return True
            
        except Exception as e:
            logger.error(f"Error powering on via {method}: {e}")
            return False
    
    def power_off(self, method: str = "auto", force: bool = False, 
                  verify: bool = True, timeout: int = 120) -> bool:
        """
        Power off the system
        
        Args:
            method: Method to use ('ipmi', 'redfish', 'ssh', or 'auto')
            force: Force hard power off
            verify: Verify power state after operation
            timeout: Verification timeout in seconds
            
        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Powering off system (force={force})")
        
        # Check if already off
        current_state = self.get_power_state(method)
        if current_state == PowerState.OFF:
            logger.info("System is already powered off")
            return True
        
        success = False
        
        if method == "auto":
            if self.ipmi:
                method = "ipmi"
            elif self.redfish:
                method = "redfish"
            elif self.ssh:
                method = "ssh"
        
        try:
            if method == "ipmi" and self.ipmi:
                if force:
                    success = self.ipmi.power_off()
                else:
                    success = self.ipmi.power_soft()
                    
            elif method == "redfish" and self.redfish:
                action = "ForceOff" if force else "GracefulShutdown"
                self.redfish.set_power_state(action)
                success = True
                
            elif method == "ssh" and self.ssh:
                cmd = "obmcutil poweroff" if force else "obmcutil poweroff --soft"
                rc, stdout, stderr = self.ssh.execute_command(cmd)
                success = rc == 0
            
            if not success:
                logger.error("Power off command failed")
                return False
            
            if verify:
                return self._verify_power_state(PowerState.OFF, timeout, method)
            
            return True
            
        except Exception as e:
            logger.error(f"Error powering off via {method}: {e}")
            return False
    
    def power_cycle(self, method: str = "auto", verify: bool = True, 
                    off_delay: int = 10, timeout: int = 240) -> bool:
        """
        Power cycle the system
        
        Args:
            method: Method to use ('ipmi', 'redfish', 'ssh', or 'auto')
            verify: Verify power state after operation
            off_delay: Seconds to wait in OFF state
            timeout: Total timeout in seconds
            
        Returns:
            True if successful, False otherwise
        """
        logger.info("Power cycling system")
        
        # Power off
        if not self.power_off(method=method, force=True, verify=verify, timeout=timeout//2):
            logger.error("Failed to power off during cycle")
            return False
        
        # Wait
        logger.info(f"Waiting {off_delay} seconds before power on")
        time.sleep(off_delay)
        
        # Power on
        if not self.power_on(method=method, verify=verify, timeout=timeout//2):
            logger.error("Failed to power on during cycle")
            return False
        
        logger.info("Power cycle completed successfully")
        return True
    
    def reset(self, method: str = "auto", verify: bool = True, 
              timeout: int = 120) -> bool:
        """
        Hard reset the system
        
        Args:
            method: Method to use ('ipmi', 'redfish', 'ssh', or 'auto')
            verify: Verify power state after operation
            timeout: Verification timeout in seconds
            
        Returns:
            True if successful, False otherwise
        """
        logger.info("Resetting system")
        
        success = False
        
        if method == "auto":
            if self.ipmi:
                method = "ipmi"
            elif self.redfish:
                method = "redfish"
            elif self.ssh:
                method = "ssh"
        
        try:
            if method == "ipmi" and self.ipmi:
                success = self.ipmi.power_reset()
                
            elif method == "redfish" and self.redfish:
                self.redfish.set_power_state("ForceRestart")
                success = True
                
            elif method == "ssh" and self.ssh:
                rc, stdout, stderr = self.ssh.execute_command(
                    "obmcutil chassisreset"
                )
                success = rc == 0
            
            if not success:
                logger.error("Reset command failed")
                return False
            
            if verify:
                # After reset, system should come back up
                time.sleep(5)  # Brief wait for reset to initiate
                return self._verify_power_state(PowerState.ON, timeout, method)
            
            return True
            
        except Exception as e:
            logger.error(f"Error resetting via {method}: {e}")
            return False
    
    def bmc_reboot(self, verify: bool = True, timeout: int = 300) -> bool:
        """
        Reboot the BMC (not the host)
        
        Args:
            verify: Verify BMC comes back online
            timeout: Verification timeout in seconds
            
        Returns:
            True if successful, False otherwise
        """
        logger.info("Rebooting BMC")
        
        try:
            if self.ssh:
                # Reboot BMC via SSH
                self.ssh.execute_command("reboot", timeout=5)
                
            elif self.redfish:
                # Reboot via Redfish
                self.redfish.set_power_state("ForceRestart", manager_id="bmc")
            
            elif self.ipmi:
                # BMC reset via IPMI
                self.ipmi._execute_ipmitool("mc reset cold")
            
            else:
                logger.error("No suitable method available for BMC reboot")
                return False
            
            if verify:
                logger.info(f"Waiting for BMC to come back online (timeout: {timeout}s)")
                time.sleep(30)  # Initial wait for BMC to restart
                
                start_time = time.time()
                while time.time() - start_time < timeout:
                    try:
                        # Try to get power state as connectivity test
                        state = self.get_power_state()
                        if state != PowerState.UNKNOWN:
                            logger.info("BMC is back online")
                            return True
                    except:
                        pass
                    
                    time.sleep(10)
                
                logger.error("BMC did not come back online within timeout")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error rebooting BMC: {e}")
            return False
    
    def _verify_power_state(self, expected_state: PowerState, 
                           timeout: int, method: str) -> bool:
        """
        Verify power state reaches expected state within timeout
        
        Args:
            expected_state: Expected PowerState
            timeout: Verification timeout in seconds
            method: Method to use for verification
            
        Returns:
            True if state matches within timeout, False otherwise
        """
        logger.info(f"Verifying power state is {expected_state.value} (timeout: {timeout}s)")
        
        start_time = time.time()
        last_state = PowerState.UNKNOWN
        
        while time.time() - start_time < timeout:
            try:
                current_state = self.get_power_state(method)
                
                if current_state != last_state:
                    logger.info(f"Power state: {current_state.value}")
                    last_state = current_state
                
                if current_state == expected_state:
                    logger.info(f"Power state verified: {expected_state.value}")
                    return True
                    
            except Exception as e:
                logger.debug(f"Error checking power state: {e}")
            
            time.sleep(5)
        
        logger.error(f"Power state did not reach {expected_state.value} within {timeout}s")
        return False
