"""Story concept generation from genres and themes."""
from __future__ import annotations

import random

from . import config
from .llm import LLMClient
from .models import StoryConcept

_SYSTEM = (
    "You are a development editor who originates fresh, commercially and "
    "critically viable novel concepts. You avoid clichés and high-concept "
    "gimmicks in favor of a clear human story with real stakes."
)


def generate_concept(
    llm: LLMClient,
    *,
    genre: str | None = None,
    themes: list[str] | None = None,
    seed_idea: str | None = None,
    rng: random.Random | None = None,
) -> StoryConcept:
    rng = rng or random.Random()
    genre = genre or rng.choice(list(config.GENRES))
    available_themes = config.GENRES.get(genre, [])
    if not themes:
        k = min(2, len(available_themes)) or 0
        themes = rng.sample(available_themes, k) if k else []

    prompt = (
        f"Genre: {genre}\n"
        f"Themes to explore: {', '.join(themes) if themes else '(your choice)'}\n"
        f"Seed idea: {seed_idea or '(none — invent one)'}\n\n"
        "Develop a complete novel concept. Return JSON with keys: "
        "title, genre, themes (array), logline (one sentence), premise (a short "
        "paragraph), tone, setting_summary, narrative_voice (e.g. 'close third, "
        "past tense, wry'). Make the logline specific and the premise grounded."
    )

    def fallback() -> dict:
        tone = rng.choice(config.TONES)
        lead = seed_idea or _DEFAULT_SEEDS.get(genre, "a reckoning long deferred")
        return {
            "title": _make_title(genre, rng),
            "genre": genre,
            "themes": themes,
            "logline": (
                f"When {lead}, an ordinary person must risk everything they've "
                f"built to face the truth."
            ),
            "premise": (
                f"A {genre} that follows one character through {lead}. As old "
                f"certainties give way, the story turns on {', '.join(themes) or 'change and consequence'}."
            ),
            "tone": tone,
            "setting_summary": "A specific, lived-in place rendered through sensory detail.",
            "narrative_voice": "close third person, past tense",
        }

    data = llm.complete_json(_SYSTEM, prompt, fallback=fallback)
    return StoryConcept(
        title=data.get("title", "Untitled"),
        genre=data.get("genre", genre),
        themes=data.get("themes", themes) or [],
        logline=data.get("logline", ""),
        premise=data.get("premise", ""),
        tone=data.get("tone", ""),
        setting_summary=data.get("setting_summary", ""),
        narrative_voice=data.get("narrative_voice", "close third person, past tense"),
    )


_DEFAULT_SEEDS = {
    "mystery": "a body surfaces in a town that prefers its secrets buried",
    "science fiction": "a routine signal turns out to be a message meant only for her",
    "fantasy": "a borrowed name carries a debt the old gods intend to collect",
    "thriller": "a single overheard sentence makes someone a target",
    "romance": "two people who swore off each other are forced back into the same small life",
    "historical fiction": "a quiet act of defiance ripples through a family for a generation",
    "literary fiction": "a parent's death forces a long-avoided homecoming",
}

_TITLE_NOUNS = [
    "The Long Way Home", "What the Water Keeps", "Small Hours",
    "The Quiet After", "Everything We Buried", "The Weight of Salt",
    "A Map of Burning Things", "The Last Good Year",
]


def _make_title(genre: str, rng: random.Random) -> str:
    return rng.choice(_TITLE_NOUNS)
