#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""race_tp_blend_07：双会话抢立样。

同一已干仓渥堆批，两名拼配员（两个登录会话）同时立样，
只许一条落库；落败一路须拿到「同批立样只许一条」拒因。

用法：python3 scripts/race_tp_blend_07.py [--base http://127.0.0.1:13500]
退出码：0=闸口合格（恰一条成功），1=闸口失守或服务不可达。
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


def req(base: str, method: str, path: str, token: str | None = None, body: dict | None = None):
    r = urllib.request.Request(base + path, method=method)
    if token:
        r.add_header("X-Teapile-Token", token)
    data = None
    if body is not None:
        r.add_header("Content-Type", "application/json")
        data = json.dumps(body).encode("utf-8")
    try:
        with urllib.request.urlopen(r, data=data, timeout=15) as resp:
            raw = resp.read().decode("utf-8") or "{}"
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read().decode("utf-8") or "{}")
        except Exception:
            payload = {}
        return e.code, payload


def login(base: str, username: str, password: str) -> str:
    st, body = req(base, "POST", "/api/login", body={"username": username, "password": password})
    if st != 200 or not body.get("token"):
        raise SystemExit(f"登录失败 {username}: HTTP {st} {body}")
    return str(body["token"])


def must_create(base: str, token: str, path: str, body: dict) -> None:
    st, resp = req(base, "POST", path, token=token, body=body)
    if st != 200:
        raise SystemExit(f"夹具写入失败 {path}: HTTP {st} {resp}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:13500")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    tag = str(int(time.time() * 1000))
    pile_no = f"PILE-竞渡07-{tag}"

    # 双会话：两名拼配员各自登录。
    tok_a = login(base, "dispatcher", "teapile")
    tok_b = login(base, "dispatcher", "teapile")

    # 夹具：鲜叶入仓 → 渥堆批 → 发酵终点 → 出堆干仓（已干仓）。
    must_create(base, tok_a, "/api/leaves", {
        "intake_no": f"IN-竞渡07-{tag}", "garden": "竞渡山", "wet_kg": 500, "status": "已验收",
    })
    must_create(base, tok_a, "/api/piles", {
        "pile_no": pile_no, "intake_no": f"IN-竞渡07-{tag}", "target_moisture": 18, "status": "正式渥堆",
    })
    must_create(base, tok_a, "/api/judges", {
        "judge_no": f"JG-竞渡07-{tag}", "pile_no": pile_no, "score": 88,
        "rank": "达标出堆", "status": "已达终点",
    })
    must_create(base, tok_a, "/api/drystores", {
        "store_no": f"DS-竞渡07-{tag}", "pile_no": pile_no, "days": 30, "status": "已干仓",
    })

    results: list[tuple[str, int, dict]] = []
    barrier = threading.Barrier(2)

    def worker(who: str, token: str, blend_no: str) -> None:
        barrier.wait()
        st, body = req(base, "POST", "/api/blends", token=token, body={
            "blend_no": blend_no, "pile_no": pile_no,
            "judge_no": f"JG-竞渡07-{tag}", "status": "草稿拼配", "note": "双会话抢立样",
        })
        results.append((who, st, body))

    t1 = threading.Thread(target=worker, args=("拼配员甲", tok_a, f"BL-竞渡07-{tag}-甲"))
    t2 = threading.Thread(target=worker, args=("拼配员乙", tok_b, f"BL-竞渡07-{tag}-乙"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    oks = [r for r in results if r[1] == 200]
    errs = [r for r in results if r[1] != 200]
    st, blends = req(base, "GET", "/api/blends", token=tok_a)
    rows = [r for r in (blends.get("items") or []) if r.get("pile_no") == pile_no]
    lamp_qs = urllib.parse.urlencode({"pile_no": pile_no})
    st2, lamp = req(base, "GET", f"/api/drystores/blend_lamp?{lamp_qs}", token=tok_a)

    verdict = {
        "pile_no": pile_no,
        "race": [{"actor": w, "http": s, "body": b} for w, s, b in results],
        "ok_count": len(oks),
        "err_count": len(errs),
        "reject_reason": (errs[0][2].get("error") if errs else None),
        "blend_rows_for_pile": len(rows),
        "blend_lamp": lamp if st2 == 200 else {"http": st2},
    }
    passed = (
        len(oks) == 1
        and len(errs) == 1
        and "同批立样只许一条" in str(verdict["reject_reason"] or "")
        and len(rows) == 1
    )
    verdict["verdict"] = "PASS 同批立样只许一条" if passed else "FAIL 闸口失守"
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
