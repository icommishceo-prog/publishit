"""Chapter writing — turns an outline into prose against the full story context."""
from __future__ import annotations

from .llm import LLMClient
from .memory import StoryMemory
from .models import ChapterOutline

_SYSTEM = (
    "You are an accomplished novelist with a recognizable, human voice. You write "
    "scenes, not summaries: concrete sensory detail, subtext, and dialogue that "
    "reveals character. You vary sentence length and rhythm. You never use stock "
    "AI phrasing, mechanical transitions, or over-explained emotion. You write in "
    "the established narrative voice and keep every character's voice distinct."
)


def _voice_cards(memory: StoryMemory, names: list[str]) -> str:
    cards = []
    for name in names:
        c = memory.bible.character(name)
        if not c:
            continue
        bits = [f"{c.name}: {c.speech_style or 'distinct voice'}"]
        if c.vocabulary:
            bits.append("favors: " + ", ".join(c.vocabulary))
        if c.verbal_tics:
            bits.append("tics: " + ", ".join(c.verbal_tics))
        if c.region:
            bits.append("region: " + c.region)
        cards.append("  - " + "; ".join(bits))
    return "\n".join(cards)


def write_chapter(
    llm: LLMClient,
    memory: StoryMemory,
    outline: ChapterOutline,
    *,
    max_tokens: int = 6000,
) -> str:
    context = memory.context_digest(up_to_chapter=outline.number)
    scene_names: list[str] = []
    for s in outline.scenes:
        for nm in s.characters:
            if nm not in scene_names:
                scene_names.append(nm)
    voice_cards = _voice_cards(memory, scene_names or [outline.pov])

    scene_lines = []
    for s in outline.scenes:
        scene_lines.append(
            f"  Scene {s.id} — {s.summary}\n"
            f"    setting: {s.setting}\n"
            f"    goal: {s.goal} | conflict: {s.conflict}\n"
            f"    dialogue beats: {'; '.join(s.dialogue_beats)}\n"
            f"    subtext: {s.emotional_subtext}\n"
            f"    outcome: {s.outcome}"
        )
    scenes_block = "\n".join(scene_lines)

    prompt = (
        f"{context}\n\n"
        f"=== WRITE CHAPTER {outline.number}: {outline.title} ===\n"
        f"POV: {outline.pov}\n"
        f"Chapter goal: {outline.summary}\n"
        f"Conflict progression: {outline.conflict_progression}\n"
        + (f"Twist to land: {outline.twist}\n" if outline.twist else "")
        + f"Target length: ~{outline.target_word_count} words\n\n"
        f"CHARACTER VOICES:\n{voice_cards}\n\n"
        f"SCENES TO DRAMATIZE:\n{scenes_block}\n\n"
        "Write the full chapter as finished prose. Open in scene, not exposition. "
        "Honor the narrative voice and each character's distinct voice. Show "
        "emotion through action and subtext. Vary your sentence rhythm. Do not "
        "include the chapter number or a meta header — just the prose."
    )

    def fallback() -> str:
        return _draft_from_outline(memory, outline)

    return llm.complete(_SYSTEM, prompt, max_tokens=max_tokens, fallback=fallback)


def _draft_from_outline(memory: StoryMemory, outline: ChapterOutline) -> str:
    """Deterministic offline draft.

    Intentionally readable but a little mechanical (some uniform rhythm and a
    stock phrase or two) so the revision and humanization stages have real work
    to do — mirroring what a raw first draft looks like.
    """
    pov = outline.pov or (memory.bible.characters[0].name if memory.bible.characters else "She")
    paras: list[str] = []
    for s in outline.scenes or [None]:
        setting = (s.setting if s else "the room")
        paras.append(
            f"{pov} stood in {setting}. The light was thin. The hour was late. "
            f"There was no point pretending otherwise."
        )
        if s:
            paras.append(
                f"{pov} wanted {s.goal}. {s.conflict.capitalize()}. "
                f"The tension was palpable, and {pov} couldn't help but feel it."
            )
            beats = s.dialogue_beats or ["Nothing was said for a while."]
            speakers = s.characters or [pov]
            dlg = []
            for i, beat in enumerate(beats):
                speaker = speakers[i % len(speakers)]
                dlg.append(f"\"{_beat_to_line(beat)}\" {speaker} said.")
            paras.append(" ".join(dlg))
            paras.append(
                f"In the end it came to {s.outcome}. {pov} understood. "
                f"It is important to note that nothing would be the same."
            )
    if outline.twist:
        paras.append(
            f"Then the truth arrived sideways: {outline.twist} {pov} felt the floor "
            f"tilt under the new weight of it."
        )
    return "\n\n".join(paras)


def _beat_to_line(beat: str) -> str:
    beat = beat.strip().rstrip(".")
    if not beat:
        return "I don't know what you want me to say"
    return beat[0].upper() + beat[1:]
