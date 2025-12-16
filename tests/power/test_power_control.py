"""Power Control Validation Tests

Tests for power on/off/cycle/reset operations with verification
"""

import pytest
import time
import logging
from openbmc.power_controller import PowerController, PowerState


logger = logging.getLogger(__name__)


@pytest.fixture
def power_controller(bmc_clients):
    """Create power controller with available clients"""
    return PowerController(
        ipmi_client=bmc_clients.get('ipmi'),
        redfish_client=bmc_clients.get('redfish'),
        ssh_client=bmc_clients.get('ssh')
    )


class TestPowerControl:
    """Power control test suite"""
    
    def test_get_power_state(self, power_controller):
        """Test getting current power state"""
        state = power_controller.get_power_state()
        assert state in [PowerState.ON, PowerState.OFF], \
            f"Invalid power state: {state}"
        logger.info(f"Current power state: {state.value}")
    
    def test_power_on(self, power_controller):
        """Test power on operation"""
        # Ensure system is off first
        current_state = power_controller.get_power_state()
        if current_state == PowerState.ON:
            assert power_controller.power_off(verify=True, timeout=120)
            time.sleep(10)
        
        # Power on
        assert power_controller.power_on(verify=True, timeout=120), \
            "Failed to power on system"
        
        # Verify state
        state = power_controller.get_power_state()
        assert state == PowerState.ON, f"Expected ON but got {state.value}"
    
    def test_power_off_graceful(self, power_controller):
        """Test graceful power off"""
        # Ensure system is on first
        current_state = power_controller.get_power_state()
        if current_state == PowerState.OFF:
            assert power_controller.power_on(verify=True, timeout=120)
            time.sleep(30)  # Let system fully boot
        
        # Graceful power off
        assert power_controller.power_off(force=False, verify=True, timeout=180), \
            "Failed to gracefully power off system"
        
        # Verify state
        state = power_controller.get_power_state()
        assert state == PowerState.OFF, f"Expected OFF but got {state.value}"
    
    def test_power_off_force(self, power_controller):
        """Test forced power off"""
        # Ensure system is on first
        current_state = power_controller.get_power_state()
        if current_state == PowerState.OFF:
            assert power_controller.power_on(verify=True, timeout=120)
            time.sleep(10)
        
        # Force power off
        assert power_controller.power_off(force=True, verify=True, timeout=120), \
            "Failed to force power off system"
        
        # Verify state
        state = power_controller.get_power_state()
        assert state == PowerState.OFF, f"Expected OFF but got {state.value}"
    
    def test_power_cycle(self, power_controller):
        """Test power cycle operation"""
        # Ensure system is on first
        current_state = power_controller.get_power_state()
        if current_state == PowerState.OFF:
            assert power_controller.power_on(verify=True, timeout=120)
            time.sleep(10)
        
        # Power cycle
        assert power_controller.power_cycle(verify=True, off_delay=10, timeout=300), \
            "Failed to power cycle system"
        
        # Verify system is back on
        state = power_controller.get_power_state()
        assert state == PowerState.ON, f"Expected ON after cycle but got {state.value}"
    
    def test_power_reset(self, power_controller):
        """Test hard reset operation"""
        # Ensure system is on first
        current_state = power_controller.get_power_state()
        if current_state == PowerState.OFF:
            assert power_controller.power_on(verify=True, timeout=120)
            time.sleep(10)
        
        # Hard reset
        assert power_controller.reset(verify=True, timeout=180), \
            "Failed to reset system"
        
        # Verify system is back on
        state = power_controller.get_power_state()
        assert state == PowerState.ON, f"Expected ON after reset but got {state.value}"
    
    @pytest.mark.stress
    def test_power_cycle_stress(self, power_controller):
        """Stress test: Multiple power cycles"""
        cycles = 10
        failures = 0
        
        logger.info(f"Starting {cycles} power cycle stress test")
        
        for i in range(cycles):
            logger.info(f"Power cycle {i+1}/{cycles}")
            
            try:
                success = power_controller.power_cycle(
                    verify=True,
                    off_delay=5,
                    timeout=240
                )
                
                if not success:
                    failures += 1
                    logger.error(f"Power cycle {i+1} failed")
                else:
                    # Brief settle time between cycles
                    time.sleep(10)
                    
            except Exception as e:
                failures += 1
                logger.error(f"Power cycle {i+1} exception: {e}")
        
        logger.info(f"Stress test completed: {cycles - failures}/{cycles} successful")
        
        # Allow up to 10% failure rate
        assert failures <= cycles * 0.1, \
            f"Too many failures: {failures}/{cycles}"
    
    @pytest.mark.stress
    def test_rapid_power_toggle(self, power_controller):
        """Stress test: Rapid power on/off"""
        iterations = 20
        failures = 0
        
        logger.info(f"Starting {iterations} rapid toggle stress test")
        
        for i in range(iterations):
            try:
                # Power off
                if not power_controller.power_off(force=True, verify=True, timeout=60):
                    failures += 1
                    continue
                
                time.sleep(2)
                
                # Power on
                if not power_controller.power_on(verify=True, timeout=60):
                    failures += 1
                    continue
                
                time.sleep(2)
                
            except Exception as e:
                failures += 1
                logger.error(f"Toggle {i+1} exception: {e}")
        
        logger.info(f"Rapid toggle test completed: {iterations - failures}/{iterations} successful")
        
        assert failures <= iterations * 0.1, \
            f"Too many failures: {failures}/{iterations}"
    
    def test_bmc_reboot_host_state_persist(self, power_controller):
        """Test that host power state persists across BMC reboot"""
        # Ensure host is powered on
        current_state = power_controller.get_power_state()
        if current_state == PowerState.OFF:
            assert power_controller.power_on(verify=True, timeout=120)
        
        # Record initial host state
        initial_state = power_controller.get_power_state()
        logger.info(f"Initial host state: {initial_state.value}")
        
        # Reboot BMC
        logger.info("Rebooting BMC")
        assert power_controller.bmc_reboot(verify=True, timeout=300), \
            "BMC reboot failed"
        
        # Check host state after BMC reboot
        time.sleep(30)  # Extra settle time
        final_state = power_controller.get_power_state()
        logger.info(f"Host state after BMC reboot: {final_state.value}")
        
        assert final_state == initial_state, \
            f"Host state changed from {initial_state.value} to {final_state.value}"
    
    def test_power_state_via_multiple_methods(self, power_controller):
        """Test that all available methods report consistent power state"""
        methods = []
        
        if power_controller.ipmi:
            methods.append('ipmi')
        if power_controller.redfish:
            methods.append('redfish')
        if power_controller.ssh:
            methods.append('ssh')
        
        if len(methods) < 2:
            pytest.skip("Need at least 2 methods to compare")
        
        states = {}
        for method in methods:
            states[method] = power_controller.get_power_state(method=method)
            logger.info(f"Power state via {method}: {states[method].value}")
        
        # All methods should report the same state
        unique_states = set(states.values())
        assert len(unique_states) == 1, \
            f"Inconsistent power states across methods: {states}"
    
    @pytest.mark.parametrize("off_delay", [5, 10, 20])
    def test_power_cycle_with_various_delays(self, power_controller, off_delay):
        """Test power cycle with different off delays"""
        logger.info(f"Testing power cycle with {off_delay}s delay")
        
        assert power_controller.power_cycle(
            verify=True,
            off_delay=off_delay,
            timeout=300
        ), f"Power cycle with {off_delay}s delay failed"
        
        state = power_controller.get_power_state()
        assert state == PowerState.ON
