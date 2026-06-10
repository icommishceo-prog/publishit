"""Author review and editing.

The author's primary role is reviewing and editing generated chapters — not
producing first drafts. This module is the human-in-the-loop surface: approve,
reject, edit, rewrite sections, or override a character decision. Crucially,
every edit refreshes story memory (continuity facts + human score) so later
chapters stay consistent with what the author actually changed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .humanize import analyze
from .llm import LLMClient
from .memory import StoryMemory
from .models import Chapter
from .revision.stages import ContinuityStage


@dataclass
class ChapterView:
    number: int
    title: str
    text: str
    human_score: Optional[float]
    approved: bool
    revision_notes: list[str] = field(default_factory=list)


class AuthorReview:
    def __init__(self, memory: StoryMemory, llm: LLMClient | None = None):
        self.memory = memory
        self.llm = llm or LLMClient()
        self._continuity = ContinuityStage(self.llm)

    # -- presentation ------------------------------------------------------- #
    def present(self, number: int) -> ChapterView:
        ch = self._require(number)
        return ChapterView(
            number=ch.number,
            title=ch.title,
            text=ch.text,
            human_score=ch.human_score,
            approved=ch.approved,
            revision_notes=list(ch.revision_notes),
        )

    # -- decisions ---------------------------------------------------------- #
    def approve(self, number: int) -> ChapterView:
        ch = self._require(number)
        ch.approved = True
        ch.revision_notes.append("author: approved")
        self._refresh_memory(ch)
        self._save()
        return self.present(number)

    def reject(self, number: int, reason: str = "") -> ChapterView:
        ch = self._require(number)
        ch.approved = False
        ch.revision_notes.append(f"author: rejected — {reason}" if reason else "author: rejected")
        self._save()
        return self.present(number)

    def edit_chapter(self, number: int, new_text: str) -> ChapterView:
        ch = self._require(number)
        ch.text = new_text
        ch.version += 1
        ch.human_score = analyze(new_text).human_score
        ch.revision_notes.append(f"author: edited (v{ch.version})")
        self._refresh_memory(ch)
        self._save()
        return self.present(number)

    def rewrite_section(self, number: int, old: str, new: str) -> ChapterView:
        ch = self._require(number)
        if old not in ch.text:
            raise ValueError("Section to rewrite was not found in the chapter text.")
        return self.edit_chapter(number, ch.text.replace(old, new, 1))

    def modify_character_decision(
        self, number: int, character: str, decision: str
    ) -> ChapterView:
        """Record an author override of what a character does/decides.

        This is added to story memory as a binding fact so subsequent chapters
        respect it, and noted on the chapter for the next rewrite."""
        ch = self._require(number)
        fact = f"Author decision (from Ch{number}): {character} — {decision}"
        self.memory.add_continuity(fact)
        ch.revision_notes.append(f"author: changed {character}'s decision — {decision}")
        ch.approved = False  # needs a rewrite to reflect the change
        self._save()
        return self.present(number)

    # -- memory upkeep ------------------------------------------------------ #
    def _refresh_memory(self, ch: Chapter) -> None:
        """Re-derive continuity facts from the (possibly edited) chapter."""
        outline = self.memory.bible.outline_for(ch.number)
        if outline is not None:
            self._continuity.revise(ch.text, self.memory, outline)

    def _require(self, number: int) -> Chapter:
        ch = self.memory.chapter(number)
        if ch is None:
            raise KeyError(f"Chapter {number} has not been generated yet.")
        return ch

    def _save(self) -> None:
        if self.memory.path:
            self.memory.save()
