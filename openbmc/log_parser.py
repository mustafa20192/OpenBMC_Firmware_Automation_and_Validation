"""Log Parser for OpenBMC log analysis

This module provides utilities for collecting and analyzing OpenBMC logs
including journalctl, SEL, and Redfish log entries.
"""

import re
import logging
from typing import List, Dict, Optional, Set
from datetime import datetime
from dataclasses import dataclass
from enum import Enum


logger = logging.getLogger(__name__)


class LogSeverity(Enum):
    """Log severity levels"""
    CRITICAL = "critical"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    DEBUG = "debug"


@dataclass
class LogEntry:
    """Structured log entry"""
    timestamp: str
    severity: LogSeverity
    source: str
    message: str
    raw_line: str


class LogParser:
    """Parser for OpenBMC logs"""
    
    # Common error patterns to detect
    ERROR_PATTERNS = [
        r"error|fail|failed|failure",
        r"critical|crit",
        r"panic|crash|abort",
        r"timeout|timed out",
        r"cannot|unable to",
        r"invalid|illegal",
        r"denied|refused",
        r"exception|fatal",
        r"corrupt|corruption",
        r"assert|assertion",
    ]
    
    # Patterns to ignore (noise)
    IGNORE_PATTERNS = [
        r"heartbeat",
        r"successfully",
        r"started|stopped.*service",
        r"reached target",
    ]
    
    def __init__(self, ssh_client=None):
        """
        Initialize log parser
        
        Args:
            ssh_client: SSHClient instance for remote log collection
        """
        self.ssh = ssh_client
        self.error_regex = re.compile('|'.join(ERROR_PATTERNS), re.IGNORECASE)
        self.ignore_regex = re.compile('|'.join(IGNORE_PATTERNS), re.IGNORECASE)
    
    def get_journalctl_logs(self, since: str = "1 hour ago", 
                           unit: Optional[str] = None,
                           priority: Optional[str] = None) -> List[str]:
        """
        Get journalctl logs from BMC
        
        Args:
            since: Time specification (e.g., "1 hour ago", "2023-12-01")
            unit: Filter by systemd unit
            priority: Filter by priority (0-7, or emerg..debug)
            
        Returns:
            List of log lines
        """
        if not self.ssh:
            raise RuntimeError("SSH client required for journalctl log collection")
        
        cmd = f'journalctl --no-pager --since "{since}"'
        
        if unit:
            cmd += f' -u {unit}'
        
        if priority:
            cmd += f' -p {priority}'
        
        logger.info(f"Collecting journalctl logs: {cmd}")
        
        try:
            rc, stdout, stderr = self.ssh.execute_command(cmd, timeout=60)
            
            if rc != 0:
                logger.error(f"Failed to get journalctl logs: {stderr}")
                return []
            
            lines = stdout.strip().split('\n')
            logger.info(f"Collected {len(lines)} log lines")
            return lines
            
        except Exception as e:
            logger.error(f"Error collecting journalctl logs: {e}")
            return []
    
    def get_dmesg_logs(self) -> List[str]:
        """
        Get kernel dmesg logs
        
        Returns:
            List of dmesg lines
        """
        if not self.ssh:
            raise RuntimeError("SSH client required for dmesg log collection")
        
        logger.info("Collecting dmesg logs")
        
        try:
            rc, stdout, stderr = self.ssh.execute_command("dmesg", timeout=30)
            
            if rc != 0:
                logger.error(f"Failed to get dmesg logs: {stderr}")
                return []
            
            lines = stdout.strip().split('\n')
            logger.info(f"Collected {len(lines)} dmesg lines")
            return lines
            
        except Exception as e:
            logger.error(f"Error collecting dmesg logs: {e}")
            return []
    
    def parse_journalctl_entry(self, line: str) -> Optional[LogEntry]:
        """
        Parse a journalctl log line
        
        Args:
            line: Raw log line
            
        Returns:
            LogEntry object or None if parsing fails
        """
        # Journalctl format: MMM DD HH:MM:SS hostname service[pid]: message
        pattern = r'^(\w+\s+\d+\s+\d+:\d+:\d+)\s+\S+\s+(\S+?)(?:\[\d+\])?: (.+)$'
        match = re.match(pattern, line)
        
        if not match:
            return None
        
        timestamp = match.group(1)
        source = match.group(2)
        message = match.group(3)
        
        # Determine severity from message content
        severity = self._detect_severity(message)
        
        return LogEntry(
            timestamp=timestamp,
            severity=severity,
            source=source,
            message=message,
            raw_line=line
        )
    
    def parse_ipmi_sel_entry(self, entry: Dict) -> Optional[LogEntry]:
        """
        Parse an IPMI SEL entry dictionary
        
        Args:
            entry: SEL entry from IPMIClient.get_sel_list()
            
        Returns:
            LogEntry object or None if parsing fails
        """
        if not entry:
            return None
        
        timestamp = entry.get('timestamp', 'Unknown')
        message = entry.get('description', '')
        
        severity = self._detect_severity(message)
        
        return LogEntry(
            timestamp=timestamp,
            severity=severity,
            source='IPMI_SEL',
            message=message,
            raw_line=f"{timestamp} | {message}"
        )
    
    def parse_redfish_log_entry(self, entry: Dict) -> Optional[LogEntry]:
        """
        Parse a Redfish log entry dictionary
        
        Args:
            entry: Log entry from RedfishClient.get_logs()
            
        Returns:
            LogEntry object or None if parsing fails
        """
        if not entry:
            return None
        
        timestamp = entry.get('Created', 'Unknown')
        message = entry.get('Message', '')
        severity_str = entry.get('Severity', 'OK').lower()
        
        # Map Redfish severity to LogSeverity
        severity_map = {
            'critical': LogSeverity.CRITICAL,
            'warning': LogSeverity.WARNING,
            'ok': LogSeverity.INFO
        }
        severity = severity_map.get(severity_str, LogSeverity.INFO)
        
        return LogEntry(
            timestamp=timestamp,
            severity=severity,
            source='Redfish',
            message=message,
            raw_line=f"{timestamp} | {severity_str} | {message}"
        )
    
    def find_errors(self, log_lines: List[str], 
                    context_lines: int = 2) -> List[Dict]:
        """
        Find error patterns in log lines
        
        Args:
            log_lines: List of log lines to search
            context_lines: Number of context lines to include before/after
            
        Returns:
            List of error dictionaries with context
        """
        errors = []
        
        for i, line in enumerate(log_lines):
            # Skip ignored patterns
            if self.ignore_regex.search(line):
                continue
            
            # Check for error patterns
            if self.error_regex.search(line):
                # Get context
                start = max(0, i - context_lines)
                end = min(len(log_lines), i + context_lines + 1)
                context = log_lines[start:end]
                
                error = {
                    'line_number': i,
                    'line': line,
                    'context': context,
                    'severity': self._detect_severity(line)
                }
                errors.append(error)
        
        logger.info(f"Found {len(errors)} potential errors in {len(log_lines)} lines")
        return errors
    
    def detect_boot_failures(self, log_lines: List[str]) -> List[str]:
        """
        Detect boot-related failures
        
        Args:
            log_lines: List of log lines to analyze
            
        Returns:
            List of boot failure messages
        """
        boot_failure_patterns = [
            r"failed.*start.*service",
            r"dependency failed",
            r"mount.*failed",
            r"timeout.*waiting.*device",
            r"emergency.*mode",
            r"critical.*boot",
        ]
        
        boot_regex = re.compile('|'.join(boot_failure_patterns), re.IGNORECASE)
        failures = []
        
        for line in log_lines:
            if boot_regex.search(line):
                failures.append(line)
        
        logger.info(f"Found {len(failures)} boot-related failures")
        return failures
    
    def detect_hardware_errors(self, log_lines: List[str]) -> List[str]:
        """
        Detect hardware-related errors
        
        Args:
            log_lines: List of log lines to analyze
            
        Returns:
            List of hardware error messages
        """
        hw_error_patterns = [
            r"sensor.*error|failed",
            r"i2c.*error|failed",
            r"gpio.*error|failed",
            r"thermal.*critical|error",
            r"fan.*failed|error",
            r"power supply.*failed|error",
            r"voltage.*out of range",
            r"temperature.*threshold",
            r"hardware.*error|failure",
        ]
        
        hw_regex = re.compile('|'.join(hw_error_patterns), re.IGNORECASE)
        errors = []
        
        for line in log_lines:
            if hw_regex.search(line):
                errors.append(line)
        
        logger.info(f"Found {len(errors)} hardware-related errors")
        return errors
    
    def get_unique_errors(self, errors: List[Dict]) -> List[Dict]:
        """
        Deduplicate errors by message pattern
        
        Args:
            errors: List of error dictionaries
            
        Returns:
            List of unique errors with occurrence count
        """
        error_patterns = {}
        
        for error in errors:
            # Create normalized pattern (remove timestamps, numbers, etc.)
            line = error['line']
            pattern = re.sub(r'\d+:\d+:\d+', 'HH:MM:SS', line)
            pattern = re.sub(r'\d+', 'N', pattern)
            pattern = re.sub(r'0x[0-9a-fA-F]+', '0xHEX', pattern)
            
            if pattern not in error_patterns:
                error_patterns[pattern] = {
                    'pattern': pattern,
                    'example': line,
                    'count': 0,
                    'severity': error['severity']
                }
            
            error_patterns[pattern]['count'] += 1
        
        unique_errors = sorted(
            error_patterns.values(),
            key=lambda x: x['count'],
            reverse=True
        )
        
        logger.info(f"Reduced {len(errors)} errors to {len(unique_errors)} unique patterns")
        return unique_errors
    
    def generate_summary(self, log_lines: List[str]) -> Dict:
        """
        Generate log analysis summary
        
        Args:
            log_lines: List of log lines to analyze
            
        Returns:
            Summary dictionary with statistics
        """
        errors = self.find_errors(log_lines)
        unique_errors = self.get_unique_errors(errors)
        boot_failures = self.detect_boot_failures(log_lines)
        hw_errors = self.detect_hardware_errors(log_lines)
        
        severity_counts = {
            'critical': 0,
            'error': 0,
            'warning': 0,
            'info': 0
        }
        
        for error in errors:
            severity = error['severity'].value
            if severity in severity_counts:
                severity_counts[severity] += 1
        
        summary = {
            'total_lines': len(log_lines),
            'total_errors': len(errors),
            'unique_error_patterns': len(unique_errors),
            'boot_failures': len(boot_failures),
            'hardware_errors': len(hw_errors),
            'severity_counts': severity_counts,
            'top_errors': unique_errors[:10],  # Top 10 most frequent
        }
        
        logger.info(f"Log summary: {len(log_lines)} lines, "
                   f"{len(errors)} errors, "
                   f"{len(unique_errors)} unique patterns")
        
        return summary
    
    def _detect_severity(self, message: str) -> LogSeverity:
        """
        Detect log severity from message content
        
        Args:
            message: Log message text
            
        Returns:
            LogSeverity enum
        """
        message_lower = message.lower()
        
        if any(word in message_lower for word in ['critical', 'crit', 'panic', 'fatal']):
            return LogSeverity.CRITICAL
        elif any(word in message_lower for word in ['error', 'err', 'fail', 'failed']):
            return LogSeverity.ERROR
        elif any(word in message_lower for word in ['warning', 'warn']):
            return LogSeverity.WARNING
        elif any(word in message_lower for word in ['debug', 'trace']):
            return LogSeverity.DEBUG
        else:
            return LogSeverity.INFO
