import json
from pathlib import Path

_PATH = Path(__file__).resolve().parent.parent / "contracts" / "retention.json"


def load() -> dict:
    return json.loads(_PATH.read_text())


def retention_hours() -> int:
    return load()["retention_hours"]
