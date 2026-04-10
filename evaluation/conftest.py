import pytest

# asyncio mode for the whole test suite
def pytest_configure(config):
    config.addinivalue_line("markers", "asyncio: mark test as async")
