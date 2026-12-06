# -*- coding: utf-8 -*-
"""Money 的舍入口径必须与 tax_atoms.quantize_cents 一致。

回归：Money 用的是 Decimal 的默认舍入（ROUND_HALF_EVEN），
而 quantize_cents 显式用 ROUND_HALF_UP —— 同一笔金额两处算出两个结果：
Money("0.025") = 0.02，quantize_cents("0.025") = 0.03。

运行：python tests/test_audit_chain.py
（不依赖 pytest；同时兼容 pytest 收集）
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from audit_chain import Money  # noqa: E402
from tax_atoms import quantize_cents  # noqa: E402


def test_money_uses_round_half_up() -> None:
    assert Money("0.025") == Money("0.03"), Money("0.025")
    assert Money("0.015") == Money("0.02"), Money("0.015")


def test_money_matches_quantize_cents() -> None:
    for raw in ("0.005", "0.015", "0.025", "0.035", "1.005", "2.675", "12.345"):
        assert Money(raw) == Money(quantize_cents(raw)), raw


def test_money_still_rejects_float() -> None:
    try:
        Money(0.1)
    except TypeError:
        return
    raise AssertionError("float 构造必须被拒绝")


def main() -> int:
    tests = [
        test_money_uses_round_half_up,
        test_money_matches_quantize_cents,
        test_money_still_rejects_float,
    ]
    ok, fail = 0, []
    for t in tests:
        try:
            t()
            ok += 1
        except AssertionError as exc:
            fail.append(f"{t.__name__} → {exc}")
    print(f"\nMoney 舍入口径检查：{ok} 项通过，{len(fail)} 项失败")
    for f in fail:
        print("  ✗", f)
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
