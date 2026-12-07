"""Chapter and scene outlining: beats, scenes, dialogue plans, conflict, twists."""
from __future__ import annotations

from .llm import LLMClient
from .memory import StoryMemory
from .models import ChapterOutline, Scene

_SYSTEM = (
    "You are a structural editor. You break stories into chapters and scenes "
    "with clear escalation: every scene has a goal, an obstacle, and a turn. You "
    "plant and pay off conflict, and you place twists where they reframe what "
    "came before without cheating the reader."
)


def outline_chapters(
    llm: LLMClient,
    memory: StoryMemory,
    *,
    num_chapters: int = 8,
) -> list[ChapterOutline]:
    bible = memory.bible
    context = memory.context_digest(up_to_chapter=10_000)
    pov_default = next(
        (c.name for c in bible.characters if c.role == "protagonist"),
        bible.characters[0].name if bible.characters else "",
    )

    prompt = (
        f"{context}\n\n"
        f"Plan {num_chapters} chapters. Return a JSON array; each chapter object "
        "has: number, title, summary, pov (a character name), conflict_progression "
        "(how stakes rise this chapter), twist (a string or null), target_word_count, "
        "scenes (array). Each scene object has: id, summary, setting, pov, "
        "characters (array of names), goal, conflict, dialogue_beats (array of "
        "short lines describing what gets said and left unsaid), outcome, "
        "emotional_subtext. Give 1-3 scenes per chapter and escalate across the book."
    )

    def fallback() -> list:
        chapters = []
        for n in range(1, num_chapters + 1):
            twist = None
            if n == max(2, num_chapters // 2):
                twist = "A trusted fact turns out to be false, reframing the story so far."
            if n == num_chapters - 1:
                twist = "The cost of the protagonist's goal becomes unavoidable."
            chapters.append(
                {
                    "number": n,
                    "title": _CHAPTER_TITLES[(n - 1) % len(_CHAPTER_TITLES)],
                    "summary": (
                        f"Chapter {n}: the situation tightens and {pov_default} is "
                        f"pushed one step further from safety."
                    ),
                    "pov": pov_default,
                    "conflict_progression": _ESCALATION[(n - 1) % len(_ESCALATION)],
                    "twist": twist,
                    "target_word_count": 2200,
                    "scenes": [
                        {
                            "id": f"{n}.1",
                            "summary": f"{pov_default} confronts the chapter's central problem.",
                            "setting": "a charged, specific location",
                            "pov": pov_default,
                            "characters": [c.name for c in bible.characters[:2]],
                            "goal": "get something they need and are afraid to ask for",
                            "conflict": "the other person wants something incompatible",
                            "dialogue_beats": [
                                "an opening that avoids the real subject",
                                "a question that lands harder than intended",
                                "a half-truth that will cost someone later",
                            ],
                            "outcome": "they get part of what they wanted and a new problem",
                            "emotional_subtext": "fear of being known, dressed as practicality",
                        }
                    ],
                }
            )
        return chapters

    data = llm.complete_json(_SYSTEM, prompt, fallback=fallback)
    outlines: list[ChapterOutline] = []
    for obj in data:
        scenes = [
            Scene(
                id=str(s.get("id", "")),
                summary=s.get("summary", ""),
                setting=s.get("setting", ""),
                pov=s.get("pov", obj.get("pov", pov_default)),
                characters=s.get("characters", []) or [],
                goal=s.get("goal", ""),
                conflict=s.get("conflict", ""),
                dialogue_beats=s.get("dialogue_beats", []) or [],
                outcome=s.get("outcome", ""),
                emotional_subtext=s.get("emotional_subtext", ""),
            )
            for s in obj.get("scenes", []) or []
        ]
        outlines.append(
            ChapterOutline(
                number=int(obj.get("number", len(outlines) + 1)),
                title=obj.get("title", ""),
                summary=obj.get("summary", ""),
                pov=obj.get("pov", pov_default),
                scenes=scenes,
                conflict_progression=obj.get("conflict_progression", ""),
                twist=obj.get("twist") or None,
                target_word_count=int(obj.get("target_word_count", 2200) or 2200),
            )
        )
    outlines.sort(key=lambda o: o.number)
    return outlines


_CHAPTER_TITLES = [
    "Low Tide", "The Borrowed Hour", "What the Door Knew", "Salt and Rust",
    "A Smaller Truth", "The Long Field", "Everything Owed", "After the After",
]
_ESCALATION = [
    "Establish the want and the wound; end on a small, irreversible choice.",
    "First real obstacle; the protagonist commits past the point of easy return.",
    "Stakes personalize — it's no longer abstract, it's someone they love.",
    "A win that creates a worse problem.",
    "The midpoint reframe changes what the story is about.",
    "Everything the protagonist relied on is stripped away.",
    "The lowest point forces the true choice.",
    "Consequence and cost; the change is paid for.",
]
