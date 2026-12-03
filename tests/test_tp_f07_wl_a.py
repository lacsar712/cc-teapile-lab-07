# -*- coding: utf-8 -*-
"""测甲（blend_svc）：未干仓禁立拼配样——写口闸口。

夹具：PILE-景迈03 出堆干仓仍「待干仓」（seed DS-02），拼配席已有一条草稿样。
验核只看：
  1. 立样草稿条数不动（偷立被拒，不得落库）；
  2. 拒因钉在拼配席角标（ValueError 文案含「未干仓禁立拼配样」）；
  3. 干仓仍待干仓（闸口不得回写仓态）。
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("TEAPILE_DATA", str(ROOT / ".testdata_f07"))

from db import connect  # noqa: E402
from seed import seed_data  # noqa: E402
from services import blend_svc  # noqa: E402

PILE = "PILE-景迈03"


def _blend_count(pile_no: str) -> int:
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) c FROM blend_seal WHERE pile_no=?", (pile_no,)
        ).fetchone()["c"]


def _draft_count(pile_no: str) -> int:
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) c FROM blend_seal WHERE pile_no=? AND status='草稿拼配'",
            (pile_no,),
        ).fetchone()["c"]


def _store_status(pile_no: str) -> str:
    with connect() as conn:
        row = conn.execute(
            "SELECT status FROM dry_store WHERE pile_no=? ORDER BY id DESC LIMIT 1",
            (pile_no,),
        ).fetchone()
    return str(row["status"]) if row else ""


def test_undried_pile_steal_blend_is_rejected():
    seed_data()
    assert _store_status(PILE) == "待干仓", "夹具仓态须为待干仓"
    before = _blend_count(PILE)
    drafts_before = _draft_count(PILE)

    created_id = None
    reason = ""
    try:
        item = blend_svc.create_item(
            {
                "blend_no": f"BL-景迈03-偷立-{int(time.time() * 1000)}",
                "pile_no": PILE,
                "judge_no": "JG-02",
                "status": "草稿拼配",
                "note": "未干仓偷立拼配夹具",
            },
            "拼配员甲",
        )
        created_id = item["id"]
    except ValueError as e:
        reason = str(e)

    after = _blend_count(PILE)
    if created_id is not None:
        # 红期脏行清理：偷立成功的草稿扫掉，保证夹具可重跑。
        with connect() as conn:
            conn.execute("DELETE FROM blend_seal WHERE id=?", (created_id,))
            conn.commit()

    assert created_id is None, "未干仓仍写出立样草稿且条数上涨"
    assert "未干仓禁立拼配样" in reason, "拒因须钉在拼配席角标（含「未干仓禁立拼配样」）"
    assert after == before, "立样草稿条数不动"
    assert _draft_count(PILE) == drafts_before, "草稿拼配条数不动"
    assert _store_status(PILE) == "待干仓", "干仓仍待干仓"
