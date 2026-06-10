"""Orchestrates the ordered revision stages over a chapter draft."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..humanize import analyze
from ..llm import LLMClient
from ..memory import StoryMemory
from ..models import ChapterOutline
from .stages import (
    AIPatternStage,
    CharacterVoiceStage,
    ConsistencyStage,
    ContinuityStage,
    PacingStage,
    StyleEditStage,
)


@dataclass
class RevisionResult:
    text: str
    human_score: float
    notes: list[str] = field(default_factory=list)
    passes: int = 1


class RevisionPipeline:
    """Runs the full revision sequence, with bounded re-passes to hit a score.

    Stage order mirrors a real editorial workflow:
    style → consistency → character voice → pacing → continuity → AI-pattern
    removal & human variation.
    """

    def __init__(
        self,
        llm: LLMClient,
        *,
        max_passes: int = 2,
        target_score: float = 0.72,
    ):
        self.llm = llm
        self.max_passes = max(1, max_passes)
        self.target_score = target_score
        self.stages = [
            StyleEditStage(llm),
            ConsistencyStage(llm),
            CharacterVoiceStage(llm),
            PacingStage(llm),
            ContinuityStage(llm),
            AIPatternStage(llm, target_score=target_score),
        ]

    def run(
        self, text: str, memory: StoryMemory, outline: ChapterOutline
    ) -> RevisionResult:
        notes: list[str] = []
        passes = 0
        for pass_no in range(1, self.max_passes + 1):
            passes = pass_no
            notes.append(f"--- revision pass {pass_no} ---")
            for stage in self.stages:
                result = stage.revise(text, memory, outline)
                text = result.text
                notes.extend(result.notes)
            score = analyze(text).human_score
            if score >= self.target_score:
                notes.append(f"target human score reached ({score} >= {self.target_score})")
                break
            # Continuity facts only need recording once.
            self.stages = [s for s in self.stages if not isinstance(s, ContinuityStage)] \
                if pass_no == 1 else self.stages

        final_score = analyze(text).human_score
        return RevisionResult(text=text, human_score=final_score, notes=notes, passes=passes)
