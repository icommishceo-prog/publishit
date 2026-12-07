"""Persistent story memory.

``StoryMemory`` is the single source of truth for a novel-in-progress: the story
bible, every written chapter, and a continuity log of facts established on the
page. It serializes to a single JSON file so future chapters stay consistent and
the author can stop and resume at any time.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Optional

from . import models
from .models import Chapter, StoryBible, TimelineEvent


@dataclass
class StoryMemory:
    bible: StoryBible
    chapters: list[Chapter] = field(default_factory=list)
    # Free-form facts asserted by chapters as they're written, so later chapters
    # don't contradict them (names, dates, who-knows-what, established props).
    continuity_log: list[str] = field(default_factory=list)
    path: Optional[str] = None

    # -- chapter access ----------------------------------------------------- #
    def chapter(self, number: int) -> Optional[Chapter]:
        for c in self.chapters:
            if c.number == number:
                return c
        return None

    def upsert_chapter(self, chapter: Chapter) -> None:
        for i, existing in enumerate(self.chapters):
            if existing.number == chapter.number:
                self.chapters[i] = chapter
                break
        else:
            self.chapters.append(chapter)
        self.chapters.sort(key=lambda c: c.number)

    def approved_chapters(self) -> list[Chapter]:
        return [c for c in self.chapters if c.approved]

    # -- continuity --------------------------------------------------------- #
    def add_continuity(self, *facts: str) -> None:
        for fact in facts:
            fact = fact.strip()
            if fact and fact not in self.continuity_log:
                self.continuity_log.append(fact)

    def record_timeline(self, event: TimelineEvent) -> None:
        self.bible.timeline.append(event)
        self.bible.timeline.sort(key=lambda e: e.order)

    # -- context for generation -------------------------------------------- #
    def context_digest(self, up_to_chapter: int) -> str:
        """A compact, human-readable summary of everything established so far.

        Fed into every generation prompt so the model writes against the full
        story context (characters, world, timeline, prior chapters)."""
        b = self.bible
        lines: list[str] = []
        c = b.concept
        lines.append(f"TITLE: {c.title}  ({c.genre})")
        if c.themes:
            lines.append("THEMES: " + ", ".join(c.themes))
        if c.logline:
            lines.append("LOGLINE: " + c.logline)
        if c.narrative_voice:
            lines.append("NARRATIVE VOICE: " + c.narrative_voice)
        if c.tone:
            lines.append("TONE: " + c.tone)

        if b.characters:
            lines.append("\nCHARACTERS:")
            for ch in b.characters:
                bits = [ch.name]
                if ch.role:
                    bits.append(f"({ch.role})")
                desc = " — ".join(
                    p for p in [
                        ", ".join(ch.personality),
                        f"wants {ch.goal}" if ch.goal else "",
                        f"fears {ch.fear}" if ch.fear else "",
                    ] if p
                )
                if desc:
                    bits.append(desc)
                if ch.speech_style:
                    bits.append(f"[voice: {ch.speech_style}]")
                lines.append("  - " + " ".join(bits))

        if b.relationships:
            lines.append("\nRELATIONSHIPS:")
            for r in b.relationships:
                lines.append(
                    f"  - {r.character_a} & {r.character_b}: {r.type} — {r.dynamic}"
                )

        if b.world_facts:
            lines.append("\nWORLD:")
            for w in b.world_facts:
                lines.append(f"  - [{w.category}] {w.key}: {w.value}")

        prior = [c for c in self.chapters if c.number < up_to_chapter and c.text]
        if prior:
            lines.append("\nSTORY SO FAR:")
            for ch in prior:
                summary = _first_sentences(ch.text, 2)
                lines.append(f"  - Ch{ch.number} \"{ch.title}\": {summary}")

        if self.continuity_log:
            lines.append("\nESTABLISHED FACTS (must stay consistent):")
            for fact in self.continuity_log:
                lines.append(f"  - {fact}")

        return "\n".join(lines)

    # -- persistence -------------------------------------------------------- #
    def to_dict(self) -> dict:
        return {
            "bible": models.to_dict(self.bible),
            "chapters": [models.to_dict(c) for c in self.chapters],
            "continuity_log": list(self.continuity_log),
        }

    @classmethod
    def from_dict(cls, data: dict, path: Optional[str] = None) -> "StoryMemory":
        bible = models.from_dict(StoryBible, data["bible"])
        chapters = [models.from_dict(Chapter, c) for c in data.get("chapters", [])]
        return cls(
            bible=bible,
            chapters=chapters,
            continuity_log=list(data.get("continuity_log", [])),
            path=path,
        )

    def save(self, path: Optional[str] = None) -> str:
        target = path or self.path
        if not target:
            raise ValueError("No path set for StoryMemory.save()")
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, ensure_ascii=False)
        self.path = target
        return target

    @classmethod
    def load(cls, path: str) -> "StoryMemory":
        with open(path, encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh), path=path)


def _first_sentences(text: str, n: int) -> str:
    import re

    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(sentences[:n]).strip()
