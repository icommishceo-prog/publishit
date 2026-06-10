"""End-to-end orchestration: concept → bible → outline → write → revise → review.

``NovelProject`` is the high-level handle most users want. It owns an
``LLMClient`` and a ``StoryMemory`` and walks the full production pipeline,
persisting after every step so work is never lost and chapters can be produced
one at a time for author review.
"""
from __future__ import annotations

import os
import random
import re
from dataclasses import dataclass

from . import bible as bible_mod
from . import concept as concept_mod
from . import outline as outline_mod
from . import writer as writer_mod
from .config import Settings
from .llm import LLMClient
from .memory import StoryMemory
from .models import Chapter
from .review import AuthorReview
from .revision import RevisionPipeline


@dataclass
class NovelProject:
    memory: StoryMemory
    llm: LLMClient
    settings: Settings

    # -- construction ------------------------------------------------------- #
    @classmethod
    def create(
        cls,
        *,
        genre: str | None = None,
        themes: list[str] | None = None,
        seed_idea: str | None = None,
        cast_size: int = 4,
        num_chapters: int = 8,
        settings: Settings | None = None,
        seed: int | None = None,
        save: bool = True,
    ) -> "NovelProject":
        settings = settings or Settings.from_env()
        llm = LLMClient(settings)
        rng = random.Random(seed)

        concept = concept_mod.generate_concept(
            llm, genre=genre, themes=themes, seed_idea=seed_idea, rng=rng
        )
        story_bible = bible_mod.build_bible(llm, concept, cast_size=cast_size, rng=rng)
        story_bible.chapter_outlines = []  # filled next

        memory = StoryMemory(bible=story_bible)
        memory.bible.chapter_outlines = outline_mod.outline_chapters(
            llm, memory, num_chapters=num_chapters
        )

        if save:
            memory.path = cls._default_path(settings, concept.title)
            memory.save()

        return cls(memory=memory, llm=llm, settings=settings)

    @classmethod
    def load(cls, path: str, settings: Settings | None = None) -> "NovelProject":
        settings = settings or Settings.from_env()
        memory = StoryMemory.load(path)
        return cls(memory=memory, llm=LLMClient(settings), settings=settings)

    # -- production --------------------------------------------------------- #
    def produce_chapter(self, number: int, *, revise: bool = True) -> Chapter:
        """Write and (by default) fully revise a single chapter for review."""
        outline = self.memory.bible.outline_for(number)
        if outline is None:
            raise KeyError(f"No outline for chapter {number}")

        draft = writer_mod.write_chapter(self.llm, self.memory, outline)
        notes: list[str] = []
        score = None
        text = draft

        if revise:
            pipeline = RevisionPipeline(
                self.llm,
                max_passes=self.settings.max_revision_passes,
                target_score=self.settings.target_human_score,
            )
            result = pipeline.run(draft, self.memory, outline)
            text, score, notes = result.text, result.human_score, result.notes

        chapter = Chapter(
            number=number,
            title=outline.title,
            text=text,
            human_score=score,
            revision_notes=notes,
        )
        self.memory.upsert_chapter(chapter)
        if self.memory.path:
            self.memory.save()
        return chapter

    def produce_all(self, *, revise: bool = True) -> list[Chapter]:
        return [
            self.produce_chapter(o.number, revise=revise)
            for o in self.memory.bible.chapter_outlines
        ]

    # -- author surface ----------------------------------------------------- #
    def review(self) -> AuthorReview:
        return AuthorReview(self.memory, self.llm)

    # -- export ------------------------------------------------------------- #
    def manuscript(self, *, approved_only: bool = False) -> str:
        chapters = (
            self.memory.approved_chapters() if approved_only else self.memory.chapters
        )
        parts = [f"# {self.memory.bible.concept.title}\n"]
        for ch in sorted(chapters, key=lambda c: c.number):
            parts.append(f"\n## Chapter {ch.number}: {ch.title}\n\n{ch.text}\n")
        return "\n".join(parts)

    # -- helpers ------------------------------------------------------------ #
    @staticmethod
    def _default_path(settings: Settings, title: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "untitled"
        return os.path.join(settings.project_root, f"{slug}.novel.json")
