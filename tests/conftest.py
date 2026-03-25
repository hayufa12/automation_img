import pytest
from backend.config import Settings, get_settings
from backend.main import app


def _override_settings():
    return Settings(cdp_port=9999, output_dir="./test_output")


app.dependency_overrides[get_settings] = _override_settings


@pytest.fixture
def test_settings():
    return Settings(cdp_port=9999, output_dir="./test_output")
