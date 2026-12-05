"""Fail-closed collection of Trading 212 cursor-paginated order history."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

class HistoryPaginationError(RuntimeError):
    """History could not be proven complete; recovery must remain manual."""

@dataclass(frozen=True)
class HistoricalOrderCollection:
    items: tuple[dict[str, Any], ...]
    pages_fetched: int
    complete: bool
    next_page_path: str | None

def _next_cursor(next_page_path: str, expected_limit: int) -> int:
    parsed = urlsplit(next_page_path)
    if parsed.scheme or parsed.netloc or parsed.path != "/api/v0/equity/history/orders":
        raise HistoryPaginationError("Broker returned an unexpected history pagination path.")
    query = parse_qs(parsed.query, strict_parsing=True)
    if set(query) - {"limit", "cursor"}:
        raise HistoryPaginationError("Broker returned unsupported pagination parameters.")
    if "cursor" not in query or len(query["cursor"]) != 1:
        raise HistoryPaginationError("Broker pagination cursor is missing or ambiguous.")
    if "limit" in query:
        try:
            supplied_limit = int(query["limit"][0])
        except (TypeError, ValueError):
            raise HistoryPaginationError("Broker pagination limit is invalid.") from None
        if len(query["limit"]) != 1 or supplied_limit != expected_limit:
            raise HistoryPaginationError("Broker pagination limit changed unexpectedly.")
    raw = query["cursor"][0]
    if not raw.isdigit():
        raise HistoryPaginationError("Broker pagination cursor is not a non-negative integer.")
    return int(raw)

def collect_historical_orders(
    fetch_page: Callable[..., dict[str, Any]], *, limit: int = 50, max_pages: int = 100
) -> HistoricalOrderCollection:
    """Fetch every page or raise; never label a truncated result complete."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit must be an integer between 1 and 50.")
    if isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1:
        raise ValueError("max_pages must be a positive integer.")
    collected: list[dict[str, Any]] = []
    seen_ids: dict[int, dict[str, Any]] = {}
    seen_cursors: set[int] = set()
    cursor: int | None = None
    pages = 0
    while True:
        if pages >= max_pages:
            raise HistoryPaginationError("History page safety limit reached; completeness is unproven.")
        page = fetch_page(limit=limit, cursor=cursor)
        pages += 1
        if not isinstance(page, dict) or not isinstance(page.get("items"), list):
            raise HistoryPaginationError("Historical-order page has an invalid shape.")
        for item in page["items"]:
            if not isinstance(item, dict):
                raise HistoryPaginationError("Historical-order page contains a non-object item.")
            order = item.get("order", item)
            if not isinstance(order, dict):
                raise HistoryPaginationError("Historical-order item has an invalid order object.")
            order_id = order.get("id")
            if isinstance(order_id, int) and not isinstance(order_id, bool):
                prior = seen_ids.get(order_id)
                if prior is not None:
                    if prior != item:
                        raise HistoryPaginationError("Conflicting duplicate order ID across history pages.")
                    continue
                seen_ids[order_id] = item
            collected.append(item)
        next_path = page.get("nextPagePath")
        if next_path is None:
            return HistoricalOrderCollection(tuple(collected), pages, True, None)
        if not isinstance(next_path, str) or not next_path:
            raise HistoryPaginationError("Historical-order nextPagePath is invalid.")
        next_cursor = _next_cursor(next_path, limit)
        if next_cursor in seen_cursors or next_cursor == cursor:
            raise HistoryPaginationError("Broker repeated a pagination cursor.")
        seen_cursors.add(next_cursor)
        cursor = next_cursor
