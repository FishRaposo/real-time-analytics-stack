"""SQLAlchemy ORM models for durable event storage.

The :class:`Event` table is the long-term home for ingested analytics events.
It coexists with the JSONL replay log (``FileEventStore``): JSONL is the
append-only durability/replay layer, while the database powers historical
filtered queries that would be expensive to scan from flat files.
"""

from shared_core.database import Base, TimestampMixin, UUIDMixin
from sqlalchemy import JSON, Column, Float, String


class Event(Base, UUIDMixin, TimestampMixin):
    """A single analytics event persisted to the database."""

    __tablename__ = "events"

    event_name = Column(String(200), nullable=False, index=True)
    user_id = Column(String(200), nullable=False, index=True)
    # Event time (epoch seconds), distinct from created_at (ingest time).
    event_timestamp = Column(Float, nullable=False, index=True)
    properties = Column(JSON, nullable=False, default=dict)

    def to_event(self) -> dict:
        """Render this row back into the canonical in-memory event dict."""
        return {
            "event_name": self.event_name,
            "user_id": self.user_id,
            "properties": self.properties or {},
            "timestamp": self.event_timestamp,
        }
