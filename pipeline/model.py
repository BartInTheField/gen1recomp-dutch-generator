from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CorpusRecord:
    qid: str | None
    language: str
    text: str
    game: str = "red"
    source: str = ""
    english: str | None = None
    override: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str | None:
        return self.qid

    @property
    def value(self) -> str:
        return self.override if self.override is not None else self.text


@dataclass
class Alignment:
    qid: str
    game: str
    english: CorpusRecord
    target: CorpusRecord | None
    method: str
    override: str | None = None
    target_lang: str = "nl"
    provenance: dict[str, Any] = field(default_factory=dict)

    @property
    def translation(self) -> str | None:
        if self.override is not None:
            return self.override
        return self.target.value if self.target else None

    def as_dict(self) -> dict[str, Any]:
        row = {
            "qid": self.qid,
            "game": self.game,
            "english": self.english.text,
            "target_lang": self.target_lang,
            "translation": self.translation,
            "method": self.method,
        }
        if self.override is not None:
            row["override"] = self.override
        if self.provenance:
            row["provenance"] = self.provenance
        return row
