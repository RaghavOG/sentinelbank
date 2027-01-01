"""Entry point for hosting: `app:app`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from sentinelbank.api import create_app  # noqa: E402

app = create_app()
