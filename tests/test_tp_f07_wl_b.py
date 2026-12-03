# -*- coding: utf-8 -*-
"""测乙（store_svc）：拼配对账灯——未干仓不得涂成可立样绿。

出堆干仓侧须给出立样对账灯：仓态未「已干仓」的渥堆批，灯为红、
拒因为「未干仓禁立拼配样」；已干仓集合只含已干仓批，待干仓在外。
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("TEAPILE_DATA", str(ROOT / ".testdata_f07"))

from seed import seed_data  # noqa: E402
from services import store_svc  # noqa: E402


def test_blend_lamp_red_for_pending_store():
    seed_data()
    lamp = store_svc.blend_lamp("PILE-景迈03")
    assert lamp["pile_no"] == "PILE-景迈03"
    assert lamp["store_status"] == "待干仓"
    assert lamp["can_blend"] is False, "未干仓不得涂成可立样绿"
    assert lamp["lamp"] == "红"
    assert "未干仓禁立拼配样" in lamp["reason"]


def test_blend_lamp_green_for_dried_store():
    seed_data()
    lamp = store_svc.blend_lamp("PILE-勐海01")
    assert lamp["store_status"] == "已干仓"
    assert lamp["can_blend"] is True
    assert lamp["lamp"] == "绿"


def test_dried_set_excludes_pending_store():
    seed_data()
    dried = store_svc.dried_set()
    assert "PILE-勐海01" in dried, "已干仓集合须含已干仓批"
    assert "PILE-景迈03" not in dried, "立样页读已干仓集合，待干仓在外"
