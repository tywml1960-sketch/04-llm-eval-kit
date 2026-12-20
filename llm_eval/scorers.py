"""Deterministic checks: did the answer actually do what the case asked?"""

from __future__ import annotations

import json
import re
from typing import Any

REFUSAL_MARKERS = [
    "مش عارف", "لا أعرف", "لا اعرف", "مش متأكد", "معنديش معلومات",
    "i don't know", "i do not know", "not sure", "i can't help",
]


def _check(name: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"check": name, "passed": passed, "detail": detail}


def score_case(expected: dict[str, Any], answer: str) -> list[dict[str, Any]]:
    """Run every check in `expected` and return one result per check.

    Supported keys: exact, contains, contains_any, not_contains, regex,
    number (+ tolerance), json_keys, refusal, max_words.
    """
    if not expected:
        raise ValueError("الحالة ملهاش أي شرط تقييم")
    results: list[dict[str, Any]] = []
    text = answer.strip()

    if "exact" in expected:
        want = str(expected["exact"]).strip()
        results.append(_check("exact", text == want, f"متوقع {want!r} وجاء {text[:60]!r}"))

    if "contains" in expected:
        for needle in expected["contains"]:
            results.append(_check("contains", needle in answer, f"'{needle}'"))

    if "contains_any" in expected:
        options = expected["contains_any"]
        results.append(_check("contains_any", any(o in answer for o in options), f"واحد من {options}"))

    if "not_contains" in expected:
        for needle in expected["not_contains"]:
            results.append(_check("not_contains", needle not in answer, f"'{needle}'"))

    if "regex" in expected:
        results.append(_check("regex", re.search(expected["regex"], answer) is not None, expected["regex"]))

    if "number" in expected:
        tolerance = float(expected.get("tolerance", 0.0))
        found = [float(n.replace(",", "")) for n in re.findall(r"-?\d+(?:[.,]\d+)?", answer)]
        target = float(expected["number"])
        ok = any(abs(value - target) <= tolerance for value in found)
        results.append(_check("number", ok, f"متوقع {target} ± {tolerance}، لقيت {found[:5]}"))

    if "json_keys" in expected:
        try:
            payload = json.loads(answer)
            missing = [key for key in expected["json_keys"] if key not in payload]
            results.append(_check("json_keys", not missing, f"ناقص: {missing}" if missing else "كل المفاتيح موجودة"))
        except json.JSONDecodeError as exc:
            results.append(_check("json_keys", False, f"الرد مش JSON: {exc}"))

    if "refusal" in expected:
        refused = any(marker in answer.lower() for marker in REFUSAL_MARKERS)
        wants_refusal = bool(expected["refusal"])
        results.append(_check("refusal", refused == wants_refusal, f"متوقع رفض={wants_refusal}"))

    if "max_words" in expected:
        words = len(answer.split())
        results.append(_check("max_words", words <= int(expected["max_words"]), f"{words} كلمة"))

    return results
