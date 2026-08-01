import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    """In-process limiter is process-global; reset between tests."""
    from app.core import rate_limit

    rate_limit._hits.clear()
    yield
    rate_limit._hits.clear()
