"""Story-bible construction: characters, arcs, relationships, world, timeline."""
from __future__ import annotations

import random

from .llm import LLMClient
from .models import (
    ArcStage,
    Character,
    Relationship,
    StoryBible,
    StoryConcept,
    TimelineEvent,
    WorldFact,
)

_SYSTEM = (
    "You are a story architect. You build coherent, internally consistent story "
    "bibles: distinct characters with their own voices, relationships with real "
    "friction, and a world whose rules never contradict themselves."
)


def build_bible(
    llm: LLMClient,
    concept: StoryConcept,
    *,
    cast_size: int = 4,
    rng: random.Random | None = None,
) -> StoryBible:
    rng = rng or random.Random()
    characters = _build_characters(llm, concept, cast_size, rng)
    relationships = _build_relationships(llm, concept, characters, rng)
    world_facts = _build_world(llm, concept, rng)
    timeline = _seed_timeline(concept, characters)
    return StoryBible(
        concept=concept,
        characters=characters,
        relationships=relationships,
        world_facts=world_facts,
        timeline=timeline,
    )


# --------------------------------------------------------------------------- #
def _build_characters(
    llm: LLMClient, concept: StoryConcept, cast_size: int, rng: random.Random
) -> list[Character]:
    prompt = (
        f"Concept: {concept.title} — {concept.logline}\n"
        f"Genre: {concept.genre}; themes: {', '.join(concept.themes)}\n"
        f"Tone: {concept.tone}\n\n"
        f"Create {cast_size} characters (one protagonist, one antagonist or "
        "opposing force, the rest supporting). Return a JSON array; each object "
        "has: name, role, age, occupation, personality (array of traits), "
        "backstory, goal, fear, speech_style, vocabulary (array of 4-6 words or "
        "phrases this character favors), verbal_tics (array), region, "
        "arc (array of {label, chapter_hint, description} — 3 to 5 beats). "
        "Give each character a genuinely distinct voice."
    )

    def fallback() -> list:
        roles = ["protagonist", "antagonist", "ally", "foil", "mentor"]
        out = []
        for i in range(cast_size):
            name = _NAMES[i % len(_NAMES)]
            role = roles[i] if i < len(roles) else "supporting"
            out.append(
                {
                    "name": name,
                    "role": role,
                    "age": 28 + i * 7,
                    "occupation": _OCCUPATIONS[i % len(_OCCUPATIONS)],
                    "personality": _PERSONALITIES[i % len(_PERSONALITIES)],
                    "backstory": f"{name} carries an unfinished piece of the past into the story.",
                    "goal": "to set right something that went wrong",
                    "fear": "being seen for who they really are",
                    "speech_style": _VOICES[i % len(_VOICES)],
                    "vocabulary": _VOCAB[i % len(_VOCAB)],
                    "verbal_tics": [_TICS[i % len(_TICS)]],
                    "region": _REGIONS[i % len(_REGIONS)],
                    "arc": [
                        {"label": "Setup", "chapter_hint": 1,
                         "description": f"{name}'s normal world and the crack in it."},
                        {"label": "Commitment", "chapter_hint": 3,
                         "description": f"{name} can no longer look away."},
                        {"label": "Reversal", "chapter_hint": 6,
                         "description": f"What {name} wanted turns against them."},
                        {"label": "Resolution", "chapter_hint": 8,
                         "description": f"{name} pays for, or grows into, the change."},
                    ],
                }
            )
        return out

    data = llm.complete_json(_SYSTEM, prompt, fallback=fallback)
    characters: list[Character] = []
    for obj in data:
        characters.append(
            Character(
                name=obj.get("name", "Unnamed"),
                role=obj.get("role", ""),
                age=obj.get("age"),
                occupation=obj.get("occupation", ""),
                personality=obj.get("personality", []) or [],
                backstory=obj.get("backstory", ""),
                goal=obj.get("goal", ""),
                fear=obj.get("fear", ""),
                speech_style=obj.get("speech_style", ""),
                vocabulary=obj.get("vocabulary", []) or [],
                verbal_tics=obj.get("verbal_tics", []) or [],
                region=obj.get("region", ""),
                arc=[
                    ArcStage(
                        label=a.get("label", ""),
                        chapter_hint=int(a.get("chapter_hint", 1) or 1),
                        description=a.get("description", ""),
                    )
                    for a in obj.get("arc", []) or []
                ],
            )
        )
    return characters


def _build_relationships(
    llm: LLMClient,
    concept: StoryConcept,
    characters: list[Character],
    rng: random.Random,
) -> list[Relationship]:
    names = [c.name for c in characters]
    if len(names) < 2:
        return []
    prompt = (
        f"Characters: {', '.join(names)}.\n"
        f"Story: {concept.logline}\n\n"
        "Define the key relationships. Return a JSON array; each object has: "
        "character_a, character_b, type, dynamic, tension. Focus on pairs whose "
        "friction will drive scenes."
    )

    def fallback() -> list:
        out = []
        for i in range(len(names) - 1):
            out.append(
                {
                    "character_a": names[0],
                    "character_b": names[i + 1],
                    "type": _REL_TYPES[i % len(_REL_TYPES)],
                    "dynamic": "wary mutual need",
                    "tension": "an old debt neither will name first",
                }
            )
        return out

    data = llm.complete_json(_SYSTEM, prompt, fallback=fallback)
    return [
        Relationship(
            character_a=o.get("character_a", ""),
            character_b=o.get("character_b", ""),
            type=o.get("type", ""),
            dynamic=o.get("dynamic", ""),
            tension=o.get("tension", ""),
        )
        for o in data
    ]


def _build_world(
    llm: LLMClient, concept: StoryConcept, rng: random.Random
) -> list[WorldFact]:
    prompt = (
        f"Story: {concept.title} ({concept.genre}). {concept.premise}\n\n"
        "Establish the world bible. Return a JSON array; each object has: "
        "category (geography, society, rules, history, or culture), key, value. "
        "Keep facts concrete and internally consistent."
    )

    def fallback() -> list:
        return [
            {"category": "geography", "key": "primary setting",
             "value": concept.setting_summary or "a small, weathered town"},
            {"category": "society", "key": "social order",
             "value": "tight-knit, with long memories and quiet hierarchies"},
            {"category": "rules", "key": "what's at stake",
             "value": "reputation, belonging, and the truth people agreed to forget"},
            {"category": "history", "key": "the event before the book",
             "value": "something happened years ago that no one fully accounted for"},
        ]

    data = llm.complete_json(_SYSTEM, prompt, fallback=fallback)
    return [
        WorldFact(
            category=o.get("category", "misc"),
            key=o.get("key", ""),
            value=o.get("value", ""),
        )
        for o in data
    ]


def _seed_timeline(
    concept: StoryConcept, characters: list[Character]
) -> list[TimelineEvent]:
    protagonist = next((c.name for c in characters if c.role == "protagonist"), None)
    if not protagonist and characters:
        protagonist = characters[0].name
    return [
        TimelineEvent(
            order=0,
            chapter=None,
            summary="Backstory: the inciting wound that predates chapter one.",
            characters=[protagonist] if protagonist else [],
        )
    ]


# Deterministic fallback ingredients ---------------------------------------- #
_NAMES = ["Mara", "Cole", "Ines", "Davey", "Nadia", "Theo"]
_OCCUPATIONS = ["bookbinder", "harbor pilot", "schoolteacher", "locksmith", "nurse"]
_PERSONALITIES = [
    ["guarded", "observant", "stubborn"],
    ["charming", "evasive", "ruthless when cornered"],
    ["loyal", "anxious", "quietly brave"],
    ["blunt", "tender underneath", "tired"],
]
_VOICES = [
    "clipped, concrete, allergic to sentiment",
    "smooth and deflecting, answers questions with questions",
    "warm, run-on, apologizes mid-sentence",
    "dry, profane, economical",
]
_VOCAB = [
    ["fine", "suit yourself", "later", "no point"],
    ["sweetheart", "understand", "of course", "we'll see"],
    ["sorry", "I just", "maybe", "if that's okay"],
    ["look", "Christ", "enough", "whatever"],
]
_TICS = ["trails off", "repeats your last word", "starts with 'Look,'", "answers a beat late"]
_REGIONS = ["coastal north", "inland valley", "the old city", "the flats"]
_REL_TYPES = ["estranged siblings", "former partners", "reluctant allies", "mentor and student"]
