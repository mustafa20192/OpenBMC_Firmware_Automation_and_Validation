"""SSH Client for OpenBMC interactions

This module provides SSH connectivity to OpenBMC devices for executing
commands, retrieving logs, and performing system operations.
"""

import time
import logging
from typing import Optional, Tuple
import paramiko
from paramiko.ssh_exception import SSHException, AuthenticationException


logger = logging.getLogger(__name__)


class SSHClient:
    """SSH client for OpenBMC device communication"""
    
    def __init__(self, hostname: str, username: str, password: str, 
                 port: int = 22, timeout: int = 30):
        """
        Initialize SSH client
        
        Args:
            hostname: BMC IP address or hostname
            username: SSH username
            password: SSH password
            port: SSH port (default: 22)
            timeout: Connection timeout in seconds
        """
        self.hostname = hostname
        self.username = username
        self.password = password
        self.port = port
        self.timeout = timeout
        self.client: Optional[paramiko.SSHClient] = None
        
    def connect(self) -> bool:
        """
        Establish SSH connection to BMC
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            logger.info(f"Connecting to {self.hostname}:{self.port}")
            self.client.connect(
                hostname=self.hostname,
                port=self.port,
                username=self.username,
                password=self.password,
                timeout=self.timeout,
                look_for_keys=False,
                allow_agent=False
            )
            logger.info(f"Successfully connected to {self.hostname}")
            return True
            
        except AuthenticationException:
            logger.error(f"Authentication failed for {self.username}@{self.hostname}")
            return False
        except SSHException as e:
            logger.error(f"SSH error connecting to {self.hostname}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error connecting to {self.hostname}: {e}")
            return False
    
    def execute_command(self, command: str, timeout: int = 30) -> Tuple[int, str, str]:
        """
        Execute command on BMC via SSH
        
        Args:
            command: Command to execute
            timeout: Command execution timeout in seconds
            
        Returns:
            Tuple of (return_code, stdout, stderr)
        """
        if not self.client:
            raise RuntimeError("SSH client not connected. Call connect() first.")
        
        try:
            logger.debug(f"Executing command: {command}")
            stdin, stdout, stderr = self.client.exec_command(command, timeout=timeout)
            
            return_code = stdout.channel.recv_exit_status()
            stdout_data = stdout.read().decode('utf-8')
            stderr_data = stderr.read().decode('utf-8')
            
            logger.debug(f"Command exit code: {return_code}")
            if stdout_data:
                logger.debug(f"stdout: {stdout_data[:200]}")
            if stderr_data:
                logger.debug(f"stderr: {stderr_data[:200]}")
                
            return return_code, stdout_data, stderr_data
            
        except Exception as e:
            logger.error(f"Error executing command '{command}': {e}")
            raise
    
    def get_file(self, remote_path: str, local_path: str) -> bool:
        """
        Download file from BMC via SFTP
        
        Args:
            remote_path: Path to file on BMC
            local_path: Local path to save file
            
        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            raise RuntimeError("SSH client not connected. Call connect() first.")
        
        try:
            sftp = self.client.open_sftp()
            logger.info(f"Downloading {remote_path} to {local_path}")
            sftp.get(remote_path, local_path)
            sftp.close()
            logger.info(f"Successfully downloaded {remote_path}")
            return True
        except Exception as e:
            logger.error(f"Error downloading file {remote_path}: {e}")
            return False
    
    def put_file(self, local_path: str, remote_path: str) -> bool:
        """
        Upload file to BMC via SFTP
        
        Args:
            local_path: Local file path
            remote_path: Destination path on BMC
            
        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            raise RuntimeError("SSH client not connected. Call connect() first.")
        
        try:
            sftp = self.client.open_sftp()
            logger.info(f"Uploading {local_path} to {remote_path}")
            sftp.put(local_path, remote_path)
            sftp.close()
            logger.info(f"Successfully uploaded to {remote_path}")
            return True
        except Exception as e:
            logger.error(f"Error uploading file {local_path}: {e}")
            return False
    
    def disconnect(self):
        """Close SSH connection"""
        if self.client:
            logger.info(f"Disconnecting from {self.hostname}")
            self.client.close()
            self.client = None
    
    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()
