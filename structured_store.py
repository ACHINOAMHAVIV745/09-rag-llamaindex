import json
from datetime import date, timedelta
from pathlib import Path

from schema import StructuredQuery

ITEMS_FILE = Path("structured/items.json")
KINDS = ["decisions", "rules", "warnings"]


def load_items():
    if not ITEMS_FILE.exists():
        return None
    return json.loads(ITEMS_FILE.read_text(encoding="utf-8"))["items"]


def item_date(item):
    value = item.get("observed_at") or ""
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return date.min


def run_query(q: StructuredQuery, items: dict, today: date) -> list[dict]:
    """Runs a structured query on the extracted items. Plain Python, no LLM."""
    kinds = KINDS if q.item_type == "all" else [q.item_type]
    results = []

    for kind in kinds:
        found = []
        for item in items.get(kind, []):
            if q.keyword and q.keyword.lower() not in json.dumps(item, ensure_ascii=False).lower():
                continue
            if q.severity and kind == "warnings" and item.get("severity") != q.severity:
                continue
            if q.scope and kind == "rules" and item.get("scope") != q.scope:
                continue
            if q.since_days is not None and item_date(item) < today - timedelta(days=q.since_days):
                continue
            found.append({"type": kind, **item})

        found.sort(key=item_date, reverse=True)   # newest first
        if q.latest_only:
            found = found[:1]
        results.extend(found)

    return results