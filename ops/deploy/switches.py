"""운영 스위치 (책 14.12). 환경 변수 HANBIT_SWITCH_<NAME>=1 이 파일 값을 덮는다."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

FILE = Path(__file__).resolve().parent / "switches.yaml"


def is_on(name: str) -> bool:
    env = os.environ.get(f"HANBIT_SWITCH_{name.upper()}")
    if env is not None:
        return env == "1"
    sw = yaml.safe_load(FILE.read_text(encoding="utf-8"))["switches"]
    return bool(sw[name]["value"]) or (name != "system_off" and bool(sw["system_off"]["value"]))
