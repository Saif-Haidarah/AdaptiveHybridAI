from __future__ import annotations
"""
[الطبقة 3: العقود وهياكل البيانات]
تعريف الكيانات القياسية (ExecutionResult, KnowledgeTriplet) لتوحيد التخاطب بين الوحدات.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

@dataclass
class ExecutionResult:
    request_id: str = "req_default"
    status: str = "Executed"
    ok: bool = False
    output: dict[str, Any] = field(default_factory=dict)
    rationale: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    falsified: bool = False
    minimal_counterexample: Any = None
    coverage: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.status == "Verified" or self.output.get("passed") is True:
            self.ok = True
        elif self.ok and self.status == "Executed":
            self.output.setdefault("passed", True)

@dataclass
class KnowledgeTriplet:
    subject: str
    predicate: str
    obj: str
    domain: str = "STEM"
    importance: float = 5.0
    access_count: int = 1
    source_url: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_compact_str(self) -> str:
        return f"[{self.subject} | {self.predicate} | {self.obj}]"

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "predicate": self.predicate,
            "obj": self.obj,
            "domain": self.domain,
            "importance": round(self.importance, 2),
            "access_count": self.access_count,
            "source_url": self.source_url,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "KnowledgeTriplet":
        return cls(
            subject=str(data.get("subject", "")),
            predicate=str(data.get("predicate", "")),
            obj=str(data.get("obj", "")),
            domain=str(data.get("domain", "STEM")),
            importance=float(data.get("importance", 5.0)),
            access_count=int(data.get("access_count", 1)),
            source_url=str(data.get("source_url", "")),
            created_at=str(data.get("created_at", datetime.now(timezone.utc).isoformat())),
        )
