"""Configuration and built-in genre/theme catalogs."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


# The most capable current model. Adaptive thinking + streaming are configured
# in novelforge.llm. Override with NOVELFORGE_MODEL if needed.
DEFAULT_MODEL = "claude-opus-4-8"
DEFAULT_EFFORT = "high"


# Predefined genres and the themes that pair naturally with them. Concept
# generation samples from these unless the author supplies their own.
GENRES: dict[str, list[str]] = {
    "literary fiction": [
        "memory and loss", "the weight of family", "reinvention",
        "the gap between who we are and who we pretend to be",
    ],
    "mystery": [
        "guilt and complicity", "the cost of truth", "appearances vs. reality",
        "justice and its limits",
    ],
    "science fiction": [
        "what makes us human", "the price of progress", "isolation",
        "control and free will",
    ],
    "fantasy": [
        "power and corruption", "belonging and exile", "sacrifice",
        "the burden of prophecy",
    ],
    "thriller": [
        "trust and betrayal", "obsession", "survival",
        "the thin line between hunter and hunted",
    ],
    "romance": [
        "second chances", "vulnerability", "the fear of being known",
        "love against the odds",
    ],
    "historical fiction": [
        "duty and rebellion", "the lives history forgets", "loyalty",
        "change and the people it leaves behind",
    ],
}

TONES = [
    "wry and intimate", "tense and propulsive", "lush and elegiac",
    "spare and unsentimental", "warm but clear-eyed", "darkly comic",
]


@dataclass
class Settings:
    model: str = DEFAULT_MODEL
    effort: str = DEFAULT_EFFORT
    api_key: str | None = None
    # Force the mock backend even when a key is present (handy for tests/demos).
    use_mock: bool = False
    # Where novel projects are stored.
    project_root: str = "projects"
    # Revision behavior
    max_revision_passes: int = 2
    target_human_score: float = 0.72
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            model=os.environ.get("NOVELFORGE_MODEL", DEFAULT_MODEL),
            effort=os.environ.get("NOVELFORGE_EFFORT", DEFAULT_EFFORT),
            api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
            use_mock=os.environ.get("NOVELFORGE_USE_MOCK", "").lower()
            in ("1", "true", "yes"),
            project_root=os.environ.get("NOVELFORGE_PROJECT_ROOT", "projects"),
        )
