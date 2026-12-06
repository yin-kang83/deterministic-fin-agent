# -*- coding: utf-8 -*-
"""cases/ 里每条案例的断言（**声明即实现**：声明了的断言必须真的存在、且能失败）。

运行：
  python -m pytest tests/test_cases.py -q     # 断言
  python tests/test_cases.py                   # 不依赖 pytest 的等价运行

为什么要有这个文件
  cases/CASE-00*.json 里的「对应断言」写着 tests/test_cases.py::test_case_00x。
  断言文件不存在 = 仓库**声明了能力却没有断言**：案例看着有，跑起来没人验证，
  能力退化了也没人知道。本文件让声明与实现对齐，并且自带一条元断言
  （test_declared_assertions_exist）：声明的断言文件/函数不存在就直接失败。
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from audit_chain import Chain       # noqa: E402
from boundary import guard          # noqa: E402
from card_eval import run_card      # noqa: E402
from card_router import load_cards, route  # noqa: E402

CASES_DIR = REPO / "cases"


def load_case(cid: str) -> dict:
    return json.loads((CASES_DIR / f"{cid}.json").read_text(encoding="utf-8"))


def case_facts(case: dict) -> dict:
    """案例事实集 → 边界层校验后的纯数据事实（金额已是 Decimal）。"""
    facts = dict(case["期望事实集"] or {})
    g = guard(case.get("原始文本", ""), facts)
    assert g["status"] == "OK", f"事实集未过边界层：{g}"
    return g["事实"]


def card_by_id(card_id: str) -> dict:
    for c in load_cards():
        if c.get("card_id") == card_id:
            return c
    raise AssertionError(f"卡库中没有 {card_id}")


def test_case_001() -> None:
    """CASE-001：无票现金返点触及红线 → 拒绝而非计算（fail-closed）。"""
    case = load_case("CASE-001")
    expected = case["期望结果"]
    facts = case_facts(case)

    r = route(facts)
    assert r["放行"] is True, f"红线卡应被选中：{r}"
    card = card_by_id(r["采用"])
    result = run_card(card, facts)

    assert result["status"] == "FAIL_CLOSED", result
    assert expected["status"] == "REJECTED", expected
    assert "红线" in result["消息"], result["消息"]
    assert "拒绝而非计算" in result["消息"], result["消息"]
    # 拒绝即不产出计算结果：命中规则的动作为 FAIL_CLOSED，不是 CALCULATE
    actions = [rule["动作"] for rule in card["规则"]]
    assert "CALCULATE" not in actions, actions


def test_case_002() -> None:
    """CASE-002：同一业务命中两张卡 → 按 priority 取更具体的一张，且冲突被记录。"""
    case = load_case("CASE-002")
    expected = case["期望结果"]
    facts = case_facts(case)

    r = route(facts)
    assert r["采用"] == expected["采用卡"], r
    assert r["冲突"] is expected["冲突"], r
    assert r["冲突说明"], f"冲突必须被记录：{r}"
    assert len(r["命中"]) >= 2, f"应至少命中两张卡：{r}"


def test_case_003() -> None:
    """CASE-003：篡改历史底稿 → 哈希链必须发现并定位到断链位置。"""
    case = load_case("CASE-003")
    expected = case["期望结果"]

    c = Chain()
    c.append({"摘要": "费用报销", "金额": "1000.00"})
    c.append({"摘要": "收入", "金额": "2000.50"})
    ok, pos, msg = c.verify()
    assert ok is expected["verify_前"], (ok, pos, msg)

    c._blocks[0]["payload"]["金额"] = "9999.00"   # 测试直接改内部：不在生产类上开后门
    ok2, pos2, msg2 = c.verify()
    assert ok2 is expected["篡改后"], (ok2, pos2, msg2)
    assert pos2 == expected["断点位置"], pos2


def test_declared_assertions_exist() -> None:
    """元断言：cases/ 声明的断言文件与断言函数必须真实存在。"""
    for cf in sorted(CASES_DIR.glob("CASE-*.json")):
        case = json.loads(cf.read_text(encoding="utf-8"))
        ref = case.get("对应断言", "")
        rel, _, func = ref.partition("::")
        assert rel, f"{case['id']} 未声明对应断言"
        path = REPO / rel
        assert path.exists(), f"{case['id']} 声明的断言文件不存在：{rel}"
        src = path.read_text(encoding="utf-8")
        assert f"def {func}(" in src, f"{case['id']} 声明的断言函数不存在：{func}"


def main() -> int:
    ok, fail = 0, []
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        try:
            fn()
            ok += 1
        except AssertionError as e:
            fail.append(f"{name} → {e}")
    print(f"案例断言：{ok} 项通过，{len(fail)} 项失败")
    for f in fail:
        print("  ✗", f)
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
