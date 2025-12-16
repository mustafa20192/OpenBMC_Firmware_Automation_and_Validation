# Contributing to OpenBMC Firmware Automation Framework

Thank you for your interest in contributing! This document provides guidelines for contributing to this project.

## Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help others learn and grow

## How to Contribute

### Reporting Bugs

1. Check if the bug has already been reported in [Issues](https://github.com/yourusername/FW_AUTOMATION/issues)
2. If not, create a new issue with:
   - Clear title and description
   - Steps to reproduce
   - Expected vs actual behavior
   - Environment details (Python version, OS, BMC type)
   - Relevant logs or screenshots

### Suggesting Enhancements

1. Open an issue with the `enhancement` label
2. Describe the feature and its use case
3. Explain how it would benefit users
4. Provide examples if possible

### Pull Requests

1. Fork the repository
2. Create a feature branch from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```

3. Make your changes following the coding standards below

4. Add tests for new functionality:
   ```bash
   pytest tests/ -v
   ```

5. Update documentation (README, docstrings, etc.)

6. Commit with clear messages:
   ```bash
   git commit -m "Add feature: brief description"
   ```

7. Push to your fork:
   ```bash
   git push origin feature/your-feature-name
   ```

8. Create a Pull Request with:
   - Clear title and description
   - Reference to related issues
   - Test results
   - Screenshots/logs if applicable

## Coding Standards

### Python Style

- Follow PEP 8 style guide
- Use meaningful variable and function names
- Maximum line length: 100 characters
- Use type hints where appropriate

```python
def get_power_state(self, method: str = "auto") -> PowerState:
    """
    Get current power state
    
    Args:
        method: Method to use ('ipmi', 'redfish', 'ssh', or 'auto')
        
    Returns:
        Current PowerState
    """
    # Implementation
```

### Documentation

- Add docstrings to all public functions and classes
- Include Args, Returns, and Raises sections
- Keep docstrings up to date with code changes
- Update README for significant changes

### Testing

- Write tests for all new features
- Ensure existing tests pass
- Aim for >80% code coverage
- Use descriptive test names

```python
def test_power_cycle_with_verification(self, power_controller):
    """Test power cycle operation with state verification"""
    assert power_controller.power_cycle(verify=True, timeout=300)
```

### Commit Messages

- Use present tense ("Add feature" not "Added feature")
- Use imperative mood ("Move cursor to..." not "Moves cursor to...")
- Limit first line to 72 characters
- Reference issues and PRs where applicable

```
Add sensor threshold validation test

- Implement threshold checking for temperature sensors
- Add voltage tolerance validation
- Include fan speed range checks

Fixes #123
```

## Development Setup

1. Clone your fork:
   ```bash
   git clone https://github.com/yourusername/FW_AUTOMATION.git
   cd FW_AUTOMATION
   ```

2. Create virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install black flake8 pylint mypy  # Development tools
   ```

4. Configure test BMC:
   ```bash
   cp config/targets.yaml.example config/targets.yaml
   # Edit with your BMC details
   ```

5. Run tests:
   ```bash
   pytest tests/ -v
   ```

## Code Review Process

1. Automated checks must pass (CI/CD pipeline)
2. At least one maintainer review required
3. Address all review comments
4. Keep PR focused on single feature/fix
5. Squash commits before merge if requested

## Questions?

- Open an issue with the `question` label
- Join discussions in existing issues
- Contact maintainers directly for sensitive issues

## License

By contributing, you agree that your contributions will be licensed under the MIT License.

Thank you for contributing! 🎉
