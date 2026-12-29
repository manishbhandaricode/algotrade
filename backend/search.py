"""Smart fuzzy + acronym + popularity-ranked search for rapid POS billing.

Solves the staff pain point: typing 'chee' or 'cb' immediately puts the most
relevant & frequently ordered item (e.g. 'Cheese Balls') at rank #1 so staff
never have to scroll through dozens of 'Cheese ...' items.
"""

from __future__ import annotations

from typing import Any, Dict, List


def _initials(text: str) -> str:
    return "".join(word[0].lower() for word in text.split() if word)


def _is_subsequence(needle: str, haystack: str) -> bool:
    it = iter(haystack)
    return all(ch in it for ch in needle)


def score_menu_item(item: Dict[str, Any], query: str) -> float:
    """Return a relevance score >= 0 (0 means no match)."""
    q = query.strip().lower()
    if not q:
        # When query is empty, rank by popularity (order_count)
        return 1.0 + float(item.get("order_count", 0)) * 0.1

    name = (item.get("name") or "").lower()
    short_code = (item.get("short_code") or "").lower()
    aliases = (item.get("aliases") or "").lower()
    category = (item.get("category") or "").lower()
    initials = _initials(name)
    order_boost = min(float(item.get("order_count", 0)) * 0.05, 15.0)

    # 1. Exact short-code match (e.g. "cb" -> Cheese Balls)
    if short_code and q == short_code:
        return 200.0 + order_boost
    if short_code and short_code.startswith(q):
        return 160.0 + order_boost

    # 2. Exact word-initials match (e.g. "cb" -> Cheese Balls, "cct" -> Chilli Cheese Toast)
    if initials == q:
        return 155.0 + order_boost
    if initials.startswith(q):
        return 135.0 + order_boost

    # 3. Name starts with query (e.g. "chee" -> Cheese Balls ranked above Cheese Nachos via order_boost)
    if name.startswith(q):
        return 120.0 + order_boost

    # 4. Any word in name starts with query (e.g. "balls" -> Cheese Balls)
    words = name.split()
    if any(w.startswith(q) for w in words):
        return 100.0 + order_boost

    # 5. Substring match in name or aliases or category
    if q in name:
        return 80.0 + order_boost
    if q in aliases:
        return 65.0 + order_boost
    if q in category:
        return 50.0 + order_boost

    # 6. Multi-token match (e.g. "ch ba" -> Cheese Balls)
    tokens = q.split()
    if len(tokens) > 1 and all(
        any(w.startswith(tok) or tok in w for w in words) for tok in tokens
    ):
        return 90.0 + order_boost

    # 7. Loose subsequence match for typos / fast typing (e.g. "chsbls" -> Cheese Balls)
    compact_q = q.replace(" ", "")
    compact_name = name.replace(" ", "")
    if len(compact_q) >= 3 and _is_subsequence(compact_q, compact_name):
        return 30.0 + order_boost

    return 0.0


def search_menu_items(
    items: List[Dict[str, Any]],
    query: str,
    category: str = "ALL",
    item_type: str = "ALL",
    limit: int = 30,
) -> List[Dict[str, Any]]:
    filtered = []
    for item in items:
        if not item.get("is_active", 1):
            continue
        if item_type != "ALL" and item.get("item_type") != item_type:
            continue
        if category != "ALL" and item.get("category") != category:
            continue
        sc = score_menu_item(item, query)
        if sc > 0:
            filtered.append((sc, item))

    filtered.sort(key=lambda pair: (-pair[0], -int(pair[1].get("order_count", 0)), pair[1]["name"]))
    return [pair[1] for pair in filtered[:limit]]
