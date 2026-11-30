from __future__ import annotations

import json
from pathlib import Path

from .models import Property

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "properties.json"


def load_catalog(path: Path = DEFAULT_PATH) -> dict[str, Property]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {row["code"]: Property(**row) for row in rows}
