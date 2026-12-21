import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def config():
    # JSON is a subset of YAML 1.2. No YAML dependency is needed.
    return json.loads((ROOT / 'configs/default.yaml').read_text(encoding='utf8'))
