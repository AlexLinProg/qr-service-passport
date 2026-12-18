import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_brigade(path=None):
    # свой brigade.json рядом с проектом, если нет - берём пример
    if path:
        file = Path(path)
    elif (ROOT / "brigade.json").exists():
        file = ROOT / "brigade.json"
    else:
        file = ROOT / "brigade.example.json"
    return json.loads(file.read_text(encoding="utf-8"))
