# -*- coding: utf-8 -*-
"""争用测（pile_gate 旁证 + blend_svc 写口）：同批立样只许一条。

两名拼配员同时给同一已干仓渥堆批立样，只许一条落库；
pile_gate 旁证须同源给出「同批立样只许一条」与「未干仓禁立拼配样」。
"""
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("TEAPILE_DATA", str(ROOT / ".testdata_f07"))

from db import connect  # noqa: E402
from seed import seed_data  # noqa: E402
from services import blend_svc, leaf_svc, pile_gate, pile_svc, store_svc  # noqa: E402


def _blend_count(pile_no: str) -> int:
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) c FROM blend_seal WHERE pile_no=?", (pile_no,)
        ).fetchone()["c"]


def _make_dried_pile(tag: str) -> str:
    intake_no = f"IN-竞渡07-{tag}"
    pile_no = f"PILE-竞渡07-{tag}"
    leaf_svc.create_item(
        {"intake_no": intake_no, "garden": "竞渡山", "wet_kg": 500, "status": "已验收"},
        "dispatcher",
    )
    pile_svc.create_item(
        {"pile_no": pile_no, "intake_no": intake_no, "target_moisture": 18, "status": "正式渥堆"},
        "dispatcher",
    )
    store_svc.create_item(
        {"store_no": f"DS-竞渡07-{tag}", "pile_no": pile_no, "days": 30, "status": "已干仓"},
        "dispatcher",
    )
    return pile_no


def test_side_evidence_pins_undried_reason():
    seed_data()
    ev = pile_gate.seal_side_evidence("PILE-景迈03")
    assert ev["store_status"] == "待干仓"
    assert ev["can_seal"] is False
    assert "未干仓禁立拼配样" in ev["reason"]


def test_race_same_pile_only_one_sample():
    seed_data()
    tag = str(int(time.time() * 1000))
    pile_no = _make_dried_pile(tag)
    barrier = threading.Barrier(2)
    results = []

    def worker(actor: str, blend_no: str) -> None:
        barrier.wait()
        try:
            item = blend_svc.create_item(
                {
                    "blend_no": blend_no,
                    "pile_no": pile_no,
                    "judge_no": "JG-竞渡07",
                    "status": "草稿拼配",
                    "note": "双会话抢立样",
                },
                actor,
            )
            results.append(("ok", actor, item["blend_no"]))
        except ValueError as e:
            results.append(("err", actor, str(e)))

    t1 = threading.Thread(target=worker, args=("拼配员甲", f"BL-竞渡07-{tag}-甲"))
    t2 = threading.Thread(target=worker, args=("拼配员乙", f"BL-竞渡07-{tag}-乙"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    oks = [r for r in results if r[0] == "ok"]
    errs = [r for r in results if r[0] == "err"]
    assert len(oks) == 1, f"同一批两名拼配员同时立样只许一条成功，实际 {len(oks)} 条"
    assert len(errs) == 1, "落败的一路须拿到拒因"
    assert "同批立样只许一条" in errs[0][2]
    assert _blend_count(pile_no) == 1, "同批立样只许一条"

    ev = pile_gate.seal_side_evidence(pile_no)
    assert ev["store_status"] == "已干仓"
    assert ev["active_blend_count"] == 1
    assert ev["can_seal"] is False
    assert "同批立样只许一条" in ev["reason"]
