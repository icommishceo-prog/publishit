"""Data models for the story bible and the production state.

Everything the system knows about a novel is captured in these dataclasses and
persisted as JSON (see ``novelforge.memory``). They are plain dataclasses with a
small recursive (de)serialization helper so nested structures round-trip cleanly.
"""
from __future__ import annotations

import dataclasses
import typing
from dataclasses import dataclass, field
from typing import Any, Optional


# --------------------------------------------------------------------------- #
# Generic (de)serialization for nested dataclasses
# --------------------------------------------------------------------------- #
def to_dict(obj: Any) -> Any:
    """Recursively convert dataclasses (and containers of them) into plain data."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_dict(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, list):
        return [to_dict(v) for v in obj]
    if isinstance(obj, dict):
        return {k: to_dict(v) for k, v in obj.items()}
    return obj


def from_dict(cls: type, data: Any) -> Any:
    """Reconstruct a dataclass instance (with nested dataclasses) from plain data."""
    if data is None:
        return None
    if not (dataclasses.is_dataclass(cls) and isinstance(cls, type)):
        return data

    hints = typing.get_type_hints(cls)
    kwargs: dict[str, Any] = {}
    for f in dataclasses.fields(cls):
        if f.name not in data:
            continue
        kwargs[f.name] = _coerce(hints.get(f.name, Any), data[f.name])
    return cls(**kwargs)


def _coerce(hint: Any, value: Any) -> Any:
    """Coerce ``value`` to the annotated ``hint`` as far as dataclasses go."""
    origin = typing.get_origin(hint)
    args = typing.get_args(hint)

    # Optional[X] / Union[...]
    if origin is typing.Union:
        non_none = [a for a in args if a is not type(None)]
        if value is None or not non_none:
            return value
        return _coerce(non_none[0], value)

    if origin in (list, typing.List) and args:
        return [_coerce(args[0], v) for v in value]

    if origin in (dict, typing.Dict) and len(args) == 2:
        return {k: _coerce(args[1], v) for k, v in value.items()}

    if dataclasses.is_dataclass(hint) and isinstance(hint, type) and isinstance(value, dict):
        return from_dict(hint, value)

    return value


# --------------------------------------------------------------------------- #
# Story bible entities
# --------------------------------------------------------------------------- #
@dataclass
class ArcStage:
    """One beat in a character's transformation across the book."""
    label: str                      # e.g. "Refusal of the call"
    chapter_hint: int               # roughly where this lands
    description: str = ""


@dataclass
class Character:
    name: str
    role: str = ""                  # protagonist, antagonist, foil, mentor...
    age: Optional[int] = None
    occupation: str = ""
    personality: list[str] = field(default_factory=list)
    backstory: str = ""
    goal: str = ""
    fear: str = ""
    # Voice signature — drives character-voice validation and humanization.
    speech_style: str = ""          # cadence / register description
    vocabulary: list[str] = field(default_factory=list)   # words/phrases they favor
    verbal_tics: list[str] = field(default_factory=list)
    region: str = ""                # regional speech / dialect cues
    arc: list[ArcStage] = field(default_factory=list)


@dataclass
class Relationship:
    character_a: str
    character_b: str
    type: str = ""                  # rivals, lovers, siblings, mentor/student...
    dynamic: str = ""               # how it feels on the page
    tension: str = ""               # the unresolved friction driving scenes


@dataclass
class WorldFact:
    category: str                   # geography, politics, magic, technology, culture
    key: str
    value: str


@dataclass
class TimelineEvent:
    order: int                      # global ordering index
    chapter: Optional[int] = None
    summary: str = ""
    characters: list[str] = field(default_factory=list)


@dataclass
class StoryConcept:
    title: str
    genre: str
    themes: list[str] = field(default_factory=list)
    logline: str = ""
    premise: str = ""
    tone: str = ""
    setting_summary: str = ""
    narrative_voice: str = ""       # e.g. "close third, past tense, wry"


@dataclass
class Scene:
    id: str
    summary: str = ""
    setting: str = ""
    pov: str = ""
    characters: list[str] = field(default_factory=list)
    goal: str = ""                  # what the POV character wants here
    conflict: str = ""              # what stands in the way
    dialogue_beats: list[str] = field(default_factory=list)
    outcome: str = ""               # how the scene shifts the story
    emotional_subtext: str = ""


@dataclass
class ChapterOutline:
    number: int
    title: str = ""
    summary: str = ""
    pov: str = ""
    scenes: list[Scene] = field(default_factory=list)
    conflict_progression: str = ""
    twist: Optional[str] = None
    target_word_count: int = 2200


@dataclass
class Chapter:
    number: int
    title: str = ""
    text: str = ""
    version: int = 1
    approved: bool = False
    revision_notes: list[str] = field(default_factory=list)
    human_score: Optional[float] = None   # 0..1, from the style analyzer


@dataclass
class StoryBible:
    """The complete, evolving knowledge base for a single novel."""
    concept: StoryConcept
    characters: list[Character] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)
    world_facts: list[WorldFact] = field(default_factory=list)
    timeline: list[TimelineEvent] = field(default_factory=list)
    chapter_outlines: list[ChapterOutline] = field(default_factory=list)

    def character(self, name: str) -> Optional[Character]:
        for c in self.characters:
            if c.name.lower() == name.lower():
                return c
        return None

    def outline_for(self, number: int) -> Optional[ChapterOutline]:
        for o in self.chapter_outlines:
            if o.number == number:
                return o
        return None
