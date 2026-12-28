"""Run pytest: `python tests/run.py [pytest arguments]`.

The newest pytest-homeassistant-custom-component is made for Home Assistant 2026.10. For it to load
with 2026.12, Home Assistant has to be imported first (it replaces httpx) and one helper that moved
has to be where it was.
"""

import sys
from pathlib import Path

import homeassistant.components.logger as logger
import pytest
from homeassistant.components.logger import helpers

if not hasattr(logger, "_clear_logger_overwrites"):
    logger._clear_logger_overwrites = helpers._clear_logger_overwrites

if __name__ == "__main__":
    sys.path[0] = str(Path(__file__).parent.parent)
    sys.exit(pytest.main())
