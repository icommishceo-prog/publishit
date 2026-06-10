"""Individual revision stages.

Each stage takes the working chapter text plus context and returns a
:class:`StageResult` (possibly-revised text + human-readable notes). LLM-backed
stages fall back to a no-op offline (returning the text unchanged) so the
pipeline still runs without a key — except :class:`AIPatternStage`, whose
fallback is the deterministic humanizer, so AI-tell removal happens even offline.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..humanize import Humanizer, analyze
from ..llm import LLMClient
from ..memory import StoryMemory
from ..models import ChapterOutline


@dataclass
class StageResult:
    text: str
    notes: list[str] = field(default_factory=list)


class RevisionStage:
    name = "stage"

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def revise(
        self, text: str, memory: StoryMemory, outline: ChapterOutline
    ) -> StageResult:  # pragma: no cover - interface
        raise NotImplementedError

    # Shared helper for "rewrite the whole chapter with this guidance" stages.
    def _rewrite(self, system: str, instruction: str, text: str) -> str:
        prompt = (
            f"{instruction}\n\n"
            "Return the FULL revised chapter as prose only — no commentary, no "
            "headers. Preserve plot events and length; change only what the "
            "instruction calls for.\n\n=== CHAPTER ===\n" + text
        )
        return self.llm.complete(system, prompt, max_tokens=6000, fallback=text)


class StyleEditStage(RevisionStage):
    name = "style"

    def revise(self, text, memory, outline):
        voice = memory.bible.concept.narrative_voice or "consistent close third person"
        tone = memory.bible.concept.tone or "the established tone"
        result = self._rewrite(
            "You are a line editor refining prose at the sentence level.",
            f"Tighten the prose. Keep the narrative voice ({voice}) and tone "
            f"({tone}) consistent. Cut filler, sharpen verbs, fix awkward rhythm.",
            text,
        )
        changed = result != text
        return StageResult(result, ["style: line-edited" if changed else "style: no changes (offline)"])


class ConsistencyStage(RevisionStage):
    name = "consistency"

    def revise(self, text, memory, outline):
        facts = "\n".join(f"- {f}" for f in memory.continuity_log) or "(none yet)"
        world = "\n".join(
            f"- [{w.category}] {w.key}: {w.value}" for w in memory.bible.world_facts
        ) or "(none)"
        result = self._rewrite(
            "You are a consistency editor.",
            "Fix any contradictions with these established facts and world rules. "
            "Do not introduce new contradictions.\n"
            f"ESTABLISHED FACTS:\n{facts}\nWORLD RULES:\n{world}",
            text,
        )
        changed = result != text
        return StageResult(
            result,
            ["consistency: reconciled with story facts" if changed
             else "consistency: no changes (offline)"],
        )


class CharacterVoiceStage(RevisionStage):
    name = "voice"

    def revise(self, text, memory, outline):
        cards = []
        for c in memory.bible.characters:
            if c.name in text:
                cards.append(
                    f"- {c.name}: {c.speech_style or 'distinct'}; "
                    f"favors {', '.join(c.vocabulary) or '—'}; "
                    f"tics {', '.join(c.verbal_tics) or '—'}"
                )
        if not cards:
            return StageResult(text, ["voice: no on-page characters to validate"])
        result = self._rewrite(
            "You are a dialogue editor who guards each character's distinct voice.",
            "Make every line of dialogue sound like the right character per these "
            "voice cards. Differentiate cadence and vocabulary between speakers.\n"
            + "\n".join(cards),
            text,
        )
        changed = result != text
        return StageResult(
            result,
            ["voice: validated character voices" if changed
             else "voice: no changes (offline)"],
        )


class PacingStage(RevisionStage):
    name = "pacing"

    def revise(self, text, memory, outline):
        report = analyze(text)
        # Only push the model on pacing when rhythm is actually flat.
        if report.metrics.get("burstiness", 1) >= 0.4 and self.llm.is_mock:
            return StageResult(text, ["pacing: rhythm within range (offline)"])
        result = self._rewrite(
            "You are a pacing editor.",
            "Vary the rhythm: break up uniform sentence lengths, use white space "
            "and short beats at moments of tension, and let quieter moments "
            "breathe. Don't change events.",
            text,
        )
        changed = result != text
        return StageResult(
            result,
            ["pacing: adjusted rhythm" if changed else "pacing: no changes (offline)"],
        )


class ContinuityStage(RevisionStage):
    name = "continuity"

    def revise(self, text, memory, outline):
        # This stage also *extracts* newly-established facts for the memory.
        prompt = (
            "From this chapter, list the concrete facts a later chapter must stay "
            "consistent with (names, places, who-knows-what, objects, timing). "
            'Return JSON: {"facts": ["..."]}.\n\n' + text
        )

        def fallback() -> dict:
            facts = []
            if outline.twist:
                facts.append(f"Ch{outline.number} revealed: {outline.twist}")
            facts.append(
                f"Ch{outline.number} ({outline.title}) POV: {outline.pov}."
            )
            return {"facts": facts}

        data = self.llm.complete_json(
            "You extract continuity facts precisely.", prompt, fallback=fallback
        )
        facts = data.get("facts", []) if isinstance(data, dict) else []
        memory.add_continuity(*facts)
        return StageResult(
            text, [f"continuity: recorded {len(facts)} fact(s) for future chapters"]
        )


class AIPatternStage(RevisionStage):
    """Detect and remove AI-writing tells, then add human-like variation.

    Deterministic humanization always runs (works offline). When a real model is
    available and the text still reads mechanical, an additional guided rewrite
    targets the specific findings.
    """

    name = "humanize"

    def __init__(self, llm: LLMClient, target_score: float = 0.72):
        super().__init__(llm)
        self.humanizer = Humanizer()
        self.target_score = target_score

    def revise(self, text, memory, outline):
        notes: list[str] = []
        before = analyze(text)
        notes.append(f"humanize: pre-score {before.human_score}")

        # 1) Deterministic surgical edits (offline-capable).
        hresult = self.humanizer.humanize(text)
        text = hresult.text
        if hresult.changes:
            notes.append("humanize: " + "; ".join(hresult.changes))

        mid = analyze(text)

        # 2) Guided LLM rewrite for whatever tells remain.
        if not self.llm.is_mock and (mid.human_score < self.target_score or mid.findings):
            instruction = (
                "Rewrite to read like a human author, not an AI. Address each "
                "issue below while preserving plot, voice, and meaning:\n"
                + "\n".join(f"- {n}" for n in mid.instruction_notes())
                + "\nIntroduce natural variation: a wider range of sentence "
                "lengths, less predictable transitions, character-specific word "
                "choices, and emotional subtext over stated emotion."
            )
            rewritten = self._rewrite(
                "You are an editor who makes AI-drafted prose read as authentically "
                "human.",
                instruction,
                text,
            )
            after = analyze(rewritten)
            # Keep the rewrite only if it actually helped.
            if after.human_score >= mid.human_score:
                text = rewritten
                notes.append(f"humanize: guided rewrite -> {after.human_score}")
            else:
                notes.append("humanize: kept deterministic pass (rewrite did not improve)")

        final = analyze(text)
        notes.append(f"humanize: post-score {final.human_score}")
        return StageResult(text, notes)
