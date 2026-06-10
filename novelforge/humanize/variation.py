"""Deterministic, surgical humanization.

This complements the LLM revision pass with safe, repeatable edits that directly
remove the most mechanical AI tells:

* replace overused AI clichés with plainer phrasing (or cut them);
* thin out predictable sentence-opening transitions so they don't recur every
  few sentences.

It intentionally does *not* try to rewrite prose wholesale — that's the LLM
humanize stage's job. These edits are conservative enough to apply blindly.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .ai_patterns import PREDICTABLE_TRANSITIONS


# Cliché -> replacement. Empty string means "delete the phrase".
AI_PHRASE_REPLACEMENTS: dict[str, str] = {
    "a testament to": "a sign of",
    "it's important to note that": "",
    "it is important to note that": "",
    "it's important to note": "",
    "it is important to note": "",
    "needless to say": "",
    "at the end of the day": "in the end",
    "navigate the complexities of": "work through",
    "navigating the complexities of": "working through",
    "delve into": "look into",
    "delved into": "looked into",
    "a rich tapestry of": "a mix of",
    "rich tapestry of": "mix of",
    "a tapestry of": "a mix of",
    "a symphony of": "a mix of",
    "sent a shiver down": "ran cold down",
    "send shivers down": "run cold down",
    "the tension was palpable": "the tension showed",
    "palpable tension": "open tension",
    "a whirlwind of emotions": "too much at once",
    "couldn't help but": "",
    "in the grand scheme of things": "",
    "time seemed to stand still": "the moment stretched",
    "a beacon of hope": "a small hope",
    "myriad of": "many",
    "a myriad of": "many",
}


@dataclass
class HumanizeResult:
    text: str
    changes: list[str] = field(default_factory=list)


class Humanizer:
    def __init__(self, replacements: dict[str, str] | None = None):
        self.replacements = replacements or AI_PHRASE_REPLACEMENTS

    def humanize(self, text: str) -> HumanizeResult:
        changes: list[str] = []
        text = self._replace_phrases(text, changes)
        text = self._thin_transitions(text, changes)
        text = self._tidy_whitespace(text)
        return HumanizeResult(text=text, changes=changes)

    # -- phrase replacement ------------------------------------------------- #
    def _replace_phrases(self, text: str, changes: list[str]) -> str:
        for phrase, replacement in self.replacements.items():
            pattern = re.compile(re.escape(phrase), re.IGNORECASE)

            def _sub(match: re.Match) -> str:
                original = match.group(0)
                if not replacement:
                    return "\x00"  # mark for deletion + whitespace cleanup
                # Preserve leading capitalization of the original.
                if original[:1].isupper():
                    return replacement[:1].upper() + replacement[1:]
                return replacement

            new_text, n = pattern.subn(_sub, text)
            if n:
                changes.append(
                    f'replaced "{phrase}" x{n}'
                    if replacement
                    else f'removed "{phrase}" x{n}'
                )
                text = new_text
        # Clean up deletion markers and the now-dangling spaces/capitalization.
        text = re.sub(r"\s*\x00\s*", " ", text)
        text = _recapitalize_sentence_starts(text)
        return text

    # -- transition thinning ------------------------------------------------ #
    def _thin_transitions(self, text: str, changes: list[str]) -> str:
        # Remove the leading transition from every *other* occurrence, keeping
        # variety rather than scrubbing them all. Deterministic by index.
        seen = 0
        removed = 0

        def repl(match: re.Match) -> str:
            nonlocal seen, removed
            transition = match.group(2)
            seen += 1
            if seen % 2 == 0:  # drop every second one
                removed += 1
                rest = match.group(3)
                return match.group(1) + rest[:1].upper() + rest[1:]
            return match.group(0)

        # (boundary)(Transition)(, )(rest)
        alt = "|".join(re.escape(t) for t in PREDICTABLE_TRANSITIONS)
        pattern = re.compile(
            rf"(^|(?<=[.!?])\s+)({alt})(?:,\s+|\s+)([a-zA-Z])",
            re.IGNORECASE,
        )

        def wrap(match: re.Match) -> str:
            nonlocal seen, removed
            seen += 1
            if seen % 2 == 0:
                removed += 1
                lead = match.group(1)
                first = match.group(3)
                return f"{lead}{first.upper()}"
            return match.group(0)

        new_text = pattern.sub(wrap, text)
        if removed:
            changes.append(f"thinned predictable transitions x{removed}")
        return new_text

    @staticmethod
    def _tidy_whitespace(text: str) -> str:
        text = re.sub(r"[ \t]{2,}", " ", text)
        text = re.sub(r" +([.,;:!?])", r"\1", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def _recapitalize_sentence_starts(text: str) -> str:
    def cap(match: re.Match) -> str:
        return match.group(1) + match.group(2).upper()

    return re.sub(r"(^|[.!?]\s+)([a-z])", cap, text)


def humanize(text: str) -> HumanizeResult:
    """Module-level convenience wrapper."""
    return Humanizer().humanize(text)
