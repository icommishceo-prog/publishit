"""Multi-stage chapter revision."""
from .pipeline import RevisionPipeline, RevisionResult
from .stages import (
    AIPatternStage,
    CharacterVoiceStage,
    ConsistencyStage,
    ContinuityStage,
    PacingStage,
    StyleEditStage,
)

__all__ = [
    "RevisionPipeline",
    "RevisionResult",
    "StyleEditStage",
    "ConsistencyStage",
    "CharacterVoiceStage",
    "PacingStage",
    "ContinuityStage",
    "AIPatternStage",
]
