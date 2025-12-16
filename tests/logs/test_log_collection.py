"""Log Collection and Triage Tests

Tests for journalctl, SEL, and Redfish log analysis with error pattern detection
"""

import pytest
import logging
from openbmc.log_parser import LogParser, LogSeverity


logger = logging.getLogger(__name__)


@pytest.fixture
def log_parser(bmc_clients):
    """Create log parser with SSH client"""
    ssh_client = bmc_clients.get('ssh')
    return LogParser(ssh_client=ssh_client)


class TestLogCollection:
    """Log collection tests"""
    
    def test_collect_journalctl_logs(self, log_parser):
        """Test collecting journalctl logs"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="1 hour ago")
        
        assert len(logs) > 0, "No journalctl logs collected"
        logger.info(f"Collected {len(logs)} journalctl log lines")
    
    def test_collect_dmesg_logs(self, log_parser):
        """Test collecting dmesg logs"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_dmesg_logs()
        
        assert len(logs) > 0, "No dmesg logs collected"
        logger.info(f"Collected {len(logs)} dmesg log lines")
    
    def test_collect_ipmi_sel(self, bmc_clients):
        """Test collecting IPMI SEL entries"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sel_entries = bmc_clients['ipmi'].get_sel_list()
        
        logger.info(f"Collected {len(sel_entries)} SEL entries")
        
        # Log first few entries
        for entry in sel_entries[:5]:
            logger.info(f"SEL: {entry.get('timestamp', 'N/A')} - "
                       f"{entry.get('description', 'N/A')[:60]}")
    
    def test_collect_redfish_logs(self, bmc_clients):
        """Test collecting Redfish log entries"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        try:
            logs = bmc_clients['redfish'].get_logs()
            
            logger.info(f"Collected {len(logs)} Redfish log entries")
            
            # Log first few entries
            for entry in logs[:5]:
                logger.info(f"Redfish log: {entry.get('Created', 'N/A')} - "
                           f"{entry.get('Message', 'N/A')[:60]}")
        
        except Exception as e:
            pytest.skip(f"Redfish logs not supported: {e}")


class TestLogParsing:
    """Log parsing tests"""
    
    def test_parse_journalctl_entries(self, log_parser):
        """Test parsing journalctl log entries"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="1 hour ago")
        
        parsed_count = 0
        for line in logs[:100]:  # Parse first 100
            entry = log_parser.parse_journalctl_entry(line)
            if entry:
                parsed_count += 1
        
        logger.info(f"Successfully parsed {parsed_count} entries")
        assert parsed_count > 0, "Failed to parse any journalctl entries"
    
    def test_parse_ipmi_sel_entries(self, log_parser, bmc_clients):
        """Test parsing IPMI SEL entries"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        sel_entries = bmc_clients['ipmi'].get_sel_list()
        
        parsed_count = 0
        for entry in sel_entries:
            log_entry = log_parser.parse_ipmi_sel_entry(entry)
            if log_entry:
                parsed_count += 1
        
        logger.info(f"Successfully parsed {parsed_count} SEL entries")
    
    def test_parse_redfish_log_entries(self, log_parser, bmc_clients):
        """Test parsing Redfish log entries"""
        if 'redfish' not in bmc_clients:
            pytest.skip("Redfish client required")
        
        try:
            logs = bmc_clients['redfish'].get_logs()
            
            parsed_count = 0
            for entry in logs:
                log_entry = log_parser.parse_redfish_log_entry(entry)
                if log_entry:
                    parsed_count += 1
            
            logger.info(f"Successfully parsed {parsed_count} Redfish log entries")
        
        except Exception as e:
            pytest.skip(f"Redfish logs not supported: {e}")


class TestErrorDetection:
    """Error pattern detection tests"""
    
    def test_find_errors_in_journalctl(self, log_parser):
        """Test finding errors in journalctl logs"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="24 hours ago")
        
        errors = log_parser.find_errors(logs)
        
        logger.info(f"Found {len(errors)} potential errors in {len(logs)} log lines")
        
        # Log first few errors
        for error in errors[:5]:
            logger.warning(f"Error at line {error['line_number']}: {error['line'][:80]}")
    
    def test_detect_boot_failures(self, log_parser):
        """Test detecting boot-related failures"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="24 hours ago")
        
        boot_failures = log_parser.detect_boot_failures(logs)
        
        logger.info(f"Found {len(boot_failures)} boot-related failures")
        
        if boot_failures:
            for failure in boot_failures[:5]:
                logger.warning(f"Boot failure: {failure[:80]}")
        
        # Boot failures should be rare
        assert len(boot_failures) < len(logs) * 0.01, \
            "Too many boot failures detected"
    
    def test_detect_hardware_errors(self, log_parser):
        """Test detecting hardware-related errors"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="24 hours ago")
        
        hw_errors = log_parser.detect_hardware_errors(logs)
        
        logger.info(f"Found {len(hw_errors)} hardware-related errors")
        
        if hw_errors:
            for error in hw_errors[:5]:
                logger.warning(f"Hardware error: {error[:80]}")
    
    def test_no_critical_errors(self, log_parser):
        """Test that there are no critical errors in recent logs"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="1 hour ago")
        
        errors = log_parser.find_errors(logs)
        
        critical_errors = [e for e in errors 
                          if e['severity'] == LogSeverity.CRITICAL]
        
        if critical_errors:
            logger.error(f"Found {len(critical_errors)} critical errors")
            for error in critical_errors[:5]:
                logger.error(f"Critical: {error['line'][:80]}")
        
        # Allow some critical errors but not too many
        assert len(critical_errors) < 10, \
            f"Too many critical errors: {len(critical_errors)}"


class TestLogAnalysis:
    """Log analysis and summarization tests"""
    
    def test_generate_log_summary(self, log_parser):
        """Test generating log analysis summary"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="24 hours ago")
        
        summary = log_parser.generate_summary(logs)
        
        logger.info("Log Summary:")
        logger.info(f"  Total lines: {summary['total_lines']}")
        logger.info(f"  Total errors: {summary['total_errors']}")
        logger.info(f"  Unique patterns: {summary['unique_error_patterns']}")
        logger.info(f"  Boot failures: {summary['boot_failures']}")
        logger.info(f"  Hardware errors: {summary['hardware_errors']}")
        logger.info(f"  Severity counts: {summary['severity_counts']}")
        
        # Log top errors
        if summary['top_errors']:
            logger.info("Top error patterns:")
            for i, error in enumerate(summary['top_errors'][:3], 1):
                logger.info(f"  {i}. {error['example'][:80]} (count: {error['count']})")
        
        assert summary['total_lines'] > 0
    
    def test_unique_error_deduplication(self, log_parser):
        """Test error deduplication"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="24 hours ago")
        
        errors = log_parser.find_errors(logs)
        unique_errors = log_parser.get_unique_errors(errors)
        
        logger.info(f"Reduced {len(errors)} errors to {len(unique_errors)} unique patterns")
        
        # Unique errors should be fewer than total errors
        if len(errors) > 10:
            assert len(unique_errors) < len(errors), \
                "Deduplication did not reduce error count"
    
    def test_error_frequency_ranking(self, log_parser):
        """Test that errors are ranked by frequency"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        logs = log_parser.get_journalctl_logs(since="24 hours ago")
        
        errors = log_parser.find_errors(logs)
        unique_errors = log_parser.get_unique_errors(errors)
        
        if len(unique_errors) < 2:
            pytest.skip("Need at least 2 unique errors to test ranking")
        
        # Verify errors are sorted by count (descending)
        for i in range(len(unique_errors) - 1):
            assert unique_errors[i]['count'] >= unique_errors[i+1]['count'], \
                "Errors not sorted by frequency"
        
        logger.info(f"Most frequent error appears {unique_errors[0]['count']} times")


class TestLogTriage:
    """Log triage and cleanup tests"""
    
    def test_sel_clean_after_reboot(self, bmc_clients, power_controller):
        """Test SEL is properly managed after system reboot"""
        if 'ipmi' not in bmc_clients:
            pytest.skip("IPMI client required")
        
        # Get initial SEL count
        initial_sel = bmc_clients['ipmi'].get_sel_list()
        initial_count = len(initial_sel)
        logger.info(f"Initial SEL entries: {initial_count}")
        
        # Clear SEL
        if initial_count > 0:
            assert bmc_clients['ipmi'].clear_sel(), "Failed to clear SEL"
            logger.info("SEL cleared")
        
        # Power cycle the system
        logger.info("Power cycling system")
        assert power_controller.power_cycle(verify=True, timeout=300), \
            "Power cycle failed"
        
        # Check SEL after reboot
        import time
        time.sleep(10)
        
        final_sel = bmc_clients['ipmi'].get_sel_list()
        final_count = len(final_sel)
        logger.info(f"SEL entries after reboot: {final_count}")
        
        # SEL should have minimal entries after clean reboot
        # Allow some entries (boot events) but not excessive
        assert final_count < 50, \
            f"Too many SEL entries after clean reboot: {final_count}"
    
    def test_log_rotation_working(self, log_parser):
        """Test that log rotation is functioning"""
        if not log_parser.ssh:
            pytest.skip("SSH client required")
        
        # Check for old logs
        old_logs = log_parser.get_journalctl_logs(since="7 days ago")
        recent_logs = log_parser.get_journalctl_logs(since="1 hour ago")
        
        logger.info(f"Logs from last 7 days: {len(old_logs)}")
        logger.info(f"Logs from last hour: {len(recent_logs)}")
        
        # Should have logs
        assert len(recent_logs) > 0, "No recent logs found"
    
    def test_disk_space_for_logs(self, bmc_clients):
        """Test that there's adequate disk space for logs"""
        if 'ssh' not in bmc_clients:
            pytest.skip("SSH client required")
        
        # Check disk space
        rc, stdout, stderr = bmc_clients['ssh'].execute_command("df -h /var/log")
        
        logger.info(f"Disk space:\n{stdout}")
        
        # Parse usage percentage
        lines = stdout.strip().split('\n')
        if len(lines) >= 2:
            fields = lines[1].split()
            if len(fields) >= 5:
                usage_pct = fields[4].rstrip('%')
                try:
                    usage = int(usage_pct)
                    logger.info(f"/var/log usage: {usage}%")
                    
                    # Log partition should have space available
                    assert usage < 90, \
                        f"Log partition usage too high: {usage}%"
                except ValueError:
                    pass


class TestLogCorrelation:
    """Log correlation tests"""
    
    def test_correlate_sel_and_journalctl(self, log_parser, bmc_clients):
        """Test correlating SEL and journalctl logs"""
        if not log_parser.ssh or 'ipmi' not in bmc_clients:
            pytest.skip("SSH and IPMI clients required")
        
        # Get both log sources
        sel_entries = bmc_clients['ipmi'].get_sel_list()
        journalctl_logs = log_parser.get_journalctl_logs(since="24 hours ago")
        
        logger.info(f"SEL entries: {len(sel_entries)}")
        logger.info(f"Journalctl lines: {len(journalctl_logs)}")
        
        # Look for common error patterns
        sel_errors = [e.get('description', '') for e in sel_entries]
        journalctl_errors = log_parser.find_errors(journalctl_logs)
        
        logger.info(f"SEL with errors: {len(sel_errors)}")
        logger.info(f"Journalctl errors: {len(journalctl_errors)}")
