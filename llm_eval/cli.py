"""CLI: run an eval file, write a JSON report, exit 1 below the pass bar."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .client import ChatClient
from .runner import load_cases, run_cases, summarize


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="llm-eval", description="قيّم ردود موديل على حالات مكتوبة")
    parser.add_argument("cases", help="ملف JSONL فيه الحالات")
    parser.add_argument("--base-url", required=True, help="مثال: https://api.example.com/v1")
    parser.add_argument("--model", default="", help="اسم الموديل")
    parser.add_argument("--api-key", default="", help="مفتاح الـ API (يفضل من متغير بيئة)")
    parser.add_argument("--out", default="report.json", help="ملف التقرير")
    parser.add_argument("--min-pass", type=float, default=0.0, help="أقل نسبة نجاح مقبولة 0..1")
    args = parser.parse_args(argv)

    try:
        cases = load_cases(args.cases)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2

    client = ChatClient(args.base_url, api_key=args.api_key, model=args.model)
    results = run_cases(cases, client)
    report = summarize(results, cases)
    report["results"] = results
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"نجح {report['passed']} من {report['total']} — نسبة {report['pass_rate'] * 100:.1f}%")
    for tag, bucket in report["by_tag"].items():
        print(f"  {tag}: {bucket['passed']}/{bucket['total']}")
    for failure in report["failures"][:5]:
        print(f"  فشل: {failure['id']} {failure['error'] or failure['failed_checks'][:1]}")
    return 0 if report["pass_rate"] >= args.min_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
