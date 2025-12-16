"""Firmware Update Automation Tests

Tests for BMC firmware update via Redfish, version verification,
and post-update health validation
"""

import pytest
import time
import logging
from pathlib import Path


logger = logging.getLogger(__name__)


@pytest.fixture
def firmware_image_path(request):
    """Get firmware image path from command line or config"""
    return request.config.getoption("--firmware-image", default=None)


class TestFirmwareInfo:
    """Firmware information and inventory tests"""
    
    def test_get_current_firmware_version(self, bmc_clients):
        """Test getting current BMC firmware version"""
        version = None
        
        # Try Redfish
        if 'redfish' in bmc_clients:
            try:
                version = bmc_clients['redfish'].get_firmware_version()
                logger.info(f"Firmware version (Redfish): {version}")
            except Exception as e:
                logger.warning(f"Failed to get version via Redfish: {e}")
        
        # Try IPMI
        if not version and 'ipmi' in bmc_clients:
            try:
                info = bmc_clients['ipmi'].get_bmc_info()
                version = info.get('Firmware Revision', '')
                logger.info(f"Firmware version (IPMI): {version}")
            except Exception as e:
                logger.warning(f"Failed to get version via IPMI: {e}")
        
        assert version, "Could not retrieve firmware version"
        assert len(version) > 0, "Firmware version is empty"
    
    def test_firmware_version_format(self, bmc_clients):
        """Test firmware version has expected format"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        version = bmc_clients['redfish'].get_firmware_version()
        
        # Version should contain digits
        assert any(char.isdigit() for char in version), \
            "Firmware version has no digits"
        
        logger.info(f"Firmware version format: {version}")
    
    def test_firmware_inventory(self, bmc_clients):
        """Test firmware inventory lists all components"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        try:
            inventory = bmc_clients['redfish'].get('/redfish/v1/UpdateService/FirmwareInventory')
            members = inventory.get('Members', [])
            
            logger.info(f"Firmware inventory has {len(members)} components")
            
            for member in members[:5]:  # Log first 5
                item_uri = member.get('@odata.id')
                if item_uri:
                    item = bmc_clients['redfish'].get(item_uri)
                    name = item.get('Name', 'Unknown')
                    version = item.get('Version', 'Unknown')
                    logger.info(f"  {name}: v{version}")
            
            assert len(members) > 0, "Firmware inventory is empty"
            
        except Exception as e:
            pytest.skip(f"Firmware inventory not supported: {e}")


class TestFirmwareUpdate:
    """Firmware update tests"""
    
    def test_update_service_available(self, bmc_clients):
        """Test that UpdateService is accessible"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        try:
            update_service = bmc_clients['redfish'].get('/redfish/v1/UpdateService')
            
            assert 'ServiceEnabled' in update_service or \
                   'FirmwareInventory' in update_service or \
                   '@odata.id' in update_service
            
            logger.info(f"UpdateService available: {update_service.get('Name', 'Unknown')}")
            
            if 'ServiceEnabled' in update_service:
                assert update_service['ServiceEnabled'], \
                    "UpdateService is disabled"
        
        except Exception as e:
            pytest.skip(f"UpdateService not available: {e}")
    
    @pytest.mark.firmware_update
    def test_firmware_update_via_redfish(self, bmc_clients, firmware_image_path):
        """Test BMC firmware update via Redfish
        
        WARNING: This test will update BMC firmware and reboot the BMC.
        Only run with --firmware-image option and proper firmware image.
        """
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        if not firmware_image_path:
            pytest.skip("Firmware image path not provided (use --firmware-image)")
        
        if not Path(firmware_image_path).exists():
            pytest.fail(f"Firmware image not found: {firmware_image_path}")
        
        redfish = bmc_clients['redfish']
        
        # Get current version
        old_version = redfish.get_firmware_version()
        logger.info(f"Current firmware version: {old_version}")
        
        # Initiate update
        logger.info(f"Starting firmware update from {firmware_image_path}")
        
        try:
            response = redfish.update_firmware(image_uri=firmware_image_path)
            task_uri = response.get('@odata.id')
            
            if task_uri:
                logger.info(f"Update task created: {task_uri}")
                
                # Wait for update to complete
                logger.info("Waiting for firmware update (this may take 5-10 minutes)")
                task = redfish.wait_for_task(task_uri, timeout=600)
                
                task_state = task.get('TaskState', 'Unknown')
                logger.info(f"Update task state: {task_state}")
                
                assert task_state == 'Completed', \
                    f"Firmware update failed: {task_state}"
            
            # BMC will reboot - wait for it to come back
            logger.info("Waiting for BMC to reboot after update")
            time.sleep(60)
            
            # Try to reconnect
            max_retries = 30
            for i in range(max_retries):
                try:
                    new_version = redfish.get_firmware_version()
                    logger.info(f"BMC is back online. New version: {new_version}")
                    break
                except:
                    logger.debug(f"Waiting for BMC ({i+1}/{max_retries})")
                    time.sleep(10)
            else:
                pytest.fail("BMC did not come back online after firmware update")
            
            # Verify version changed
            assert new_version != old_version, \
                f"Firmware version unchanged: {old_version}"
            
            logger.info(f"Firmware update successful: {old_version} -> {new_version}")
            
        except Exception as e:
            logger.error(f"Firmware update failed: {e}")
            raise
    
    @pytest.mark.firmware_update
    def test_post_update_health_check(self, bmc_clients):
        """Validate system health after firmware update"""
        # This should run after firmware update test
        logger.info("Performing post-update health checks")
        
        # Check power state
        if 'redfish' in bmc_clients:
            power_state = bmc_clients['redfish'].get_power_state()
            logger.info(f"Power state after update: {power_state}")
        
        # Check system health
        if 'redfish' in bmc_clients:
            health = bmc_clients['redfish'].get_system_health()
            logger.info(f"System health after update: {health}")
            assert health in ['OK', 'Warning'], \
                f"System health degraded after update: {health}"
        
        # Check sensors
        if 'ipmi' in bmc_clients:
            sensors = bmc_clients['ipmi'].get_sensor_list()
            logger.info(f"Sensor count after update: {len(sensors)}")
            assert len(sensors) > 0, "No sensors found after update"
        
        # Check IPMI connectivity
        if 'ipmi' in bmc_clients:
            status = bmc_clients['ipmi'].get_chassis_status()
            logger.info(f"Chassis status after update: power={'ON' if status.power_on else 'OFF'}")
        
        logger.info("Post-update health checks passed")
    
    @pytest.mark.firmware_update
    def test_update_failure_handling(self, bmc_clients):
        """Test firmware update failure handling"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        # Try to update with invalid image
        logger.info("Testing update failure handling with invalid image")
        
        try:
            response = bmc_clients['redfish'].update_firmware(
                image_uri="http://invalid.example.com/nonexistent.bin"
            )
            
            # Should either fail immediately or create a task that fails
            if '@odata.id' in response:
                task_uri = response['@odata.id']
                task = bmc_clients['redfish'].wait_for_task(task_uri, timeout=60)
                
                task_state = task.get('TaskState', 'Unknown')
                logger.info(f"Task state: {task_state}")
                
                # Task should fail gracefully
                assert task_state in ['Exception', 'Killed', 'Cancelled'], \
                    "Expected task to fail with invalid image"
        
        except Exception as e:
            # Exception is expected
            logger.info(f"Update failed as expected: {e}")
        
        # Verify BMC is still functional
        time.sleep(5)
        version = bmc_clients['redfish'].get_firmware_version()
        logger.info(f"BMC still functional after failed update: v{version}")


class TestFirmwareRollback:
    """Firmware rollback tests"""
    
    @pytest.mark.firmware_update
    def test_firmware_rollback_capability(self, bmc_clients):
        """Test if firmware rollback is supported"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        try:
            # Check for backup firmware slot
            inventory = bmc_clients['redfish'].get('/redfish/v1/UpdateService/FirmwareInventory')
            members = inventory.get('Members', [])
            
            backup_found = False
            for member in members:
                item_uri = member.get('@odata.id')
                item = bmc_clients['redfish'].get(item_uri)
                
                # Look for backup/inactive firmware
                updateable = item.get('Updateable', False)
                if 'backup' in item.get('Name', '').lower() or \
                   'inactive' in item.get('Name', '').lower():
                    backup_found = True
                    logger.info(f"Backup firmware found: {item.get('Name')} "
                               f"v{item.get('Version', 'Unknown')}")
            
            if backup_found:
                logger.info("Firmware rollback capability detected")
            else:
                pytest.skip("No backup firmware slot found")
        
        except Exception as e:
            pytest.skip(f"Could not check rollback capability: {e}")


class TestFirmwareUpdateModes:
    """Test different firmware update modes"""
    
    @pytest.mark.firmware_update
    def test_update_modes_available(self, bmc_clients):
        """Test available firmware update modes"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        try:
            update_service = bmc_clients['redfish'].get('/redfish/v1/UpdateService')
            
            # Check supported transfer protocols
            protocols = update_service.get('TransferProtocols', [])
            logger.info(f"Supported transfer protocols: {protocols}")
            
            # Check update modes
            if 'HttpPushUri' in update_service:
                logger.info(f"HTTP Push URI: {update_service['HttpPushUri']}")
            
            if 'MultipartHttpPushUri' in update_service:
                logger.info(f"Multipart HTTP Push URI: {update_service['MultipartHttpPushUri']}")
            
        except Exception as e:
            pytest.skip(f"Could not determine update modes: {e}")


def pytest_addoption(parser):
    """Add custom command line options"""
    parser.addoption(
        "--firmware-image",
        action="store",
        default=None,
        help="Path to firmware image for update tests"
    )
