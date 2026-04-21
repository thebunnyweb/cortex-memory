from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field
import uuid


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MemoryCategory(str, Enum):
    IDENTITY   = "identity"
    PREFERENCE = "preference"
    GOAL       = "goal"
    EPISODE    = "episode"
    FACT       = "fact"


class Memory(BaseModel):
    id:          str              = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id:     str
    content:     str
    category:    MemoryCategory
    confidence:  float            = Field(default=1.0, ge=0.0, le=1.0)
    created_at:  datetime         = Field(default_factory=_utcnow)
    updated_at:  datetime         = Field(default_factory=_utcnow)
    metadata:    dict[str, Any]   = Field(default_factory=dict)


class ConversationMessage(BaseModel):
    role:      str
    content:   str
    timestamp: Optional[datetime] = None


class MemorySearchResult(BaseModel):
    memory: Memory
    score:  float


class UserProfile(BaseModel):
    user_id:      str
    memories:     list[Memory] = Field(default_factory=list)
    last_updated: Optional[datetime] = None

    def by_category(self, category: MemoryCategory) -> list[Memory]:
        return [m for m in self.memories if m.category == category]

    @property
    def summary(self) -> str:
        if not self.memories:
            return "No memories stored."
        by_cat: dict[str, list[str]] = {}
        for m in self.memories:
            by_cat.setdefault(m.category.value, []).append(m.content)
        lines = []
        for cat, contents in by_cat.items():
            lines.append(f"{cat.title()}:")
            for c in contents:
                lines.append(f"  - {c}")
        return "\n".join(lines)


class ExtractionResult(BaseModel):
    memories: list[dict[str, Any]]
    summary:  str
