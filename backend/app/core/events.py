"""In-process domain event bus.

The connective tissue of the platform: modules publish events
(``invoice.paid``, ``transactions.imported``, ``loan.created`` ...) and
subscribers react — recalculating financial health, generating insights,
creating notifications, writing audit entries.

Design constraints:
- Handlers run synchronously inside the request's DB session so downstream
  state (health score, insights) is consistent when the response returns.
- A failing handler must never abort the business operation that triggered
  it: failures are logged and swallowed.
- The interface is transport-agnostic; a Redis- or queue-backed bus can be
  substituted without touching publishers.
"""

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

logger = logging.getLogger("finsight.events")


@dataclass
class DomainEvent:
    name: str
    tenant_id: int
    payload: dict[str, Any] = field(default_factory=dict)
    user_id: int | None = None


Handler = Callable[[Session, DomainEvent], None]


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: Handler) -> None:
        self._subscribers[event_name].append(handler)

    def publish(self, db: Session, event: DomainEvent) -> None:
        handlers = list(self._subscribers.get(event.name, [])) + list(self._subscribers.get("*", []))
        logger.info("event %s tenant=%s handlers=%d", event.name, event.tenant_id, len(handlers))
        for handler in handlers:
            try:
                handler(db, event)
            except Exception:  # noqa: BLE001 — subscriber failure must not abort the operation
                logger.exception("event handler %s failed for %s", handler.__qualname__, event.name)

    def clear(self) -> None:
        self._subscribers.clear()


bus = EventBus()
