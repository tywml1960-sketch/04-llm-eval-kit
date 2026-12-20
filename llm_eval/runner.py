"""Run a JSONL file of cases against a client and summarise the results."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .scorers import score_case


class SupportsComplete(Protocol):
    def complete(self, prompt: str, system: str | None = None, temperature: float = 0.0) -> str: ...


@dataclass
class EvalCase:
    id: str
    prompt: str
    expected: dict[str, Any]
    tags: list[str] = field(default_factory=list)
    system: str | None = None

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "EvalCase":
        for key in ("id", "prompt", "expected"):
            if key not in payload:
                raise ValueError(f"الحالة ناقصة حقل: {key}")
        return cls(
            id=str(payload["id"]),
            prompt=str(payload["prompt"]),
            expected=payload["expected"],
            tags=list(payload.get("tags", [])),
            system=payload.get("system"),
        )


def load_cases(path: str | Path) -> list[EvalCase]:
    cases: list[EvalCase] = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        try:
            cases.append(EvalCase.from_dict(json.loads(line)))
        except json.JSONDecodeError as exc:
            raise ValueError(f"سطر {number} مش JSON صالح: {exc}") from exc
    if not cases:
        raise ValueError("الملف مفيهوش حالات")
    return cases


def run_cases(cases: list[EvalCase], client: SupportsComplete) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for case in cases:
        try:
            answer = client.complete(case.prompt, system=case.system)
            checks = score_case(case.expected, answer)
            passed = all(check["passed"] for check in checks)
            results.append({"id": case.id, "passed": passed, "answer": answer, "checks": checks, "error": None})
        except Exception as exc:  # a crashed call is a failed case, not a crashed run
            results.append({"id": case.id, "passed": False, "answer": "", "checks": [], "error": str(exc)})
    return results


def summarize(results: list[dict[str, Any]], cases: list[EvalCase]) -> dict[str, Any]:
    total = len(results)
    passed = sum(1 for result in results if result["passed"])
    by_tag: dict[str, dict[str, int]] = {}
    tags_by_id = {case.id: case.tags for case in cases}
    for result in results:
        for tag in tags_by_id.get(result["id"], []):
            bucket = by_tag.setdefault(tag, {"total": 0, "passed": 0})
            bucket["total"] += 1
            bucket["passed"] += 1 if result["passed"] else 0
    return {
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "by_tag": {
            tag: {**bucket, "pass_rate": round(bucket["passed"] / bucket["total"], 4)}
            for tag, bucket in sorted(by_tag.items())
        },
        "failures": [
            {"id": result["id"], "error": result["error"],
             "failed_checks": [check for check in result["checks"] if not check["passed"]]}
            for result in results
            if not result["passed"]
        ],
    }
