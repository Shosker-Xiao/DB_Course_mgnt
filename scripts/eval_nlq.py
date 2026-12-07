"""规则解析离线评测：文本 -> QueryPlan 意图准确率。

用法：
    python scripts/eval_nlq.py [--cases data/eval/nlq_cases.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.db.uow import uow  # noqa: E402
from app.modules.nlq import repository as repo  # noqa: E402
from app.modules.nlq.parser import parse  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(ROOT / "data/eval/nlq_cases.json"))
    args = parser.parse_args()
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    with uow(None) as conn:
        vocab = repo.load_vocab(conn)

    correct = 0
    failures = []
    for case in cases:
        result = parse(case["text"], vocab)
        ok = result["intent"] == case["intent"]
        correct += int(ok)
        if not ok:
            failures.append((case["text"], case["intent"], result["intent"]))
    total = len(cases)
    print(f"intent accuracy: {correct}/{total} = {correct / total:.1%}")
    for text, expected, actual in failures:
        print(f"  FAIL 期望 {expected:<16} 实际 {actual:<16} :: {text}")
    return 0 if correct == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
