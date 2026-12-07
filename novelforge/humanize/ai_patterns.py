"""Detect common AI-writing tells in prose.

The analyzer is fully deterministic and dependency-free. It produces a
:class:`StyleReport` with concrete metrics, a list of human-readable
:class:`Finding` objects, and a ``human_score`` in ``[0, 1]`` (higher = reads
more like a human author). The findings double as targeted instructions for the
LLM humanization pass and as a transparency surface for the author.
"""
from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field


# Overused AI expressions / clichés. Lowercase; matched case-insensitively.
AI_PHRASES: tuple[str, ...] = (
    "a testament to",
    "it's important to note",
    "it is important to note",
    "needless to say",
    "at the end of the day",
    "a tapestry of",
    "rich tapestry",
    "navigate the complexities",
    "navigating the complexities",
    "delve into",
    "delved into",
    "a symphony of",
    "send shivers down",
    "sent a shiver down",
    "shivers down her spine",
    "shivers down his spine",
    "in a world where",
    "little did she know",
    "little did he know",
    "the air was thick with",
    "a stark reminder",
    "palpable tension",
    "the tension was palpable",
    "a whirlwind of emotions",
    "a mixture of fear and",
    "couldn't help but",
    "a newfound sense of",
    "in the grand scheme of things",
    "leaves no stone unturned",
    "the weight of the world",
    "time seemed to stand still",
    "her heart raced",
    "his heart raced",
    "heart pounding in her chest",
    "heart pounding in his chest",
    "a beacon of hope",
    "ever-present",
    "myriad of",
)

# Transitions that, used to open sentences, read as mechanical/predictable.
PREDICTABLE_TRANSITIONS: tuple[str, ...] = (
    "however",
    "moreover",
    "furthermore",
    "additionally",
    "in addition",
    "consequently",
    "nevertheless",
    "nonetheless",
    "thus",
    "indeed",
    "ultimately",
    "in conclusion",
)


# --------------------------------------------------------------------------- #
# Tokenization helpers (shared with the humanizer)
# --------------------------------------------------------------------------- #
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])[\"')\]]?\s+")
_WORD = re.compile(r"[A-Za-z']+")


def split_sentences(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []
    parts: list[str] = []
    for para in text.split("\n"):
        para = para.strip()
        if not para:
            continue
        parts.extend(s.strip() for s in _SENTENCE_SPLIT.split(para) if s.strip())
    return parts


def split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


# --------------------------------------------------------------------------- #
# Report types
# --------------------------------------------------------------------------- #
@dataclass
class Finding:
    category: str           # e.g. "ai_phrase", "repetitive_openers"
    detail: str             # human-readable explanation
    severity: float         # 0..1, how much this hurts the human score
    examples: list[str] = field(default_factory=list)


@dataclass
class StyleReport:
    human_score: float
    metrics: dict = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.human_score >= 0.72

    def instruction_notes(self) -> list[str]:
        """Findings rephrased as concrete revision instructions for the LLM."""
        return [f"{f.detail}" for f in self.findings]


# --------------------------------------------------------------------------- #
# Detectors
# --------------------------------------------------------------------------- #
def _detect_ai_phrases(text: str) -> Finding | None:
    low = text.lower()
    hits = [p for p in AI_PHRASES if p in low]
    if not hits:
        return None
    severity = min(0.30, 0.06 * len(hits))
    return Finding(
        category="ai_phrase",
        detail="Remove overused AI expressions: " + ", ".join(f'"{h}"' for h in hits),
        severity=severity,
        examples=hits,
    )


def _detect_repeated_phrases(sentences: list[str], text: str) -> Finding | None:
    toks = words(text)
    if len(toks) < 12:
        return None
    repeated: list[str] = []
    for n in (3, 4):
        counts = Counter(
            " ".join(toks[i : i + n]) for i in range(len(toks) - n + 1)
        )
        for phrase, count in counts.items():
            # Ignore purely functional n-grams.
            if count >= 3 and not _is_functional(phrase):
                repeated.append(f'"{phrase}" (x{count})')
    repeated = sorted(set(repeated))
    if not repeated:
        return None
    severity = min(0.20, 0.05 * len(repeated))
    return Finding(
        category="repeated_phrase",
        detail="Vary repeated phrasing: " + "; ".join(repeated[:6]),
        severity=severity,
        examples=repeated,
    )


def _detect_opener_repetition(sentences: list[str]) -> tuple[Finding | None, float]:
    if len(sentences) < 4:
        return None, 0.0
    openers = Counter(s.split()[0].lower().strip(",.\"'") for s in sentences if s.split())
    most, count = openers.most_common(1)[0]
    ratio = count / len(sentences)
    if ratio <= 0.25:
        return None, ratio
    severity = min(0.20, (ratio - 0.25) * 0.8)
    return (
        Finding(
            category="repetitive_openers",
            detail=(
                f'{count} of {len(sentences)} sentences open with "{most}". '
                "Diversify sentence openings."
            ),
            severity=severity,
            examples=[most],
        ),
        ratio,
    )


def _detect_transitions(sentences: list[str]) -> tuple[Finding | None, float]:
    if not sentences:
        return None, 0.0
    hits: list[str] = []
    for s in sentences:
        low = s.lower()
        for t in PREDICTABLE_TRANSITIONS:
            if low.startswith(t + " ") or low.startswith(t + ","):
                hits.append(t)
                break
    density = len(hits) / len(sentences)
    if density <= 0.12:
        return None, density
    severity = min(0.20, (density - 0.12) * 1.2)
    return (
        Finding(
            category="predictable_transitions",
            detail=(
                "Too many mechanical transitions ("
                + ", ".join(sorted(set(hits)))
                + "). Cut or replace most of them."
            ),
            severity=severity,
            examples=sorted(set(hits)),
        ),
        density,
    )


def _detect_low_burstiness(lengths: list[int]) -> tuple[Finding | None, float]:
    if len(lengths) < 4:
        return None, 0.0
    mean = statistics.mean(lengths)
    if mean == 0:
        return None, 0.0
    stdev = statistics.pstdev(lengths)
    burstiness = stdev / mean
    if burstiness >= 0.40:
        return None, burstiness
    severity = min(0.22, (0.40 - burstiness) * 0.7)
    return (
        Finding(
            category="uniform_sentence_length",
            detail=(
                "Sentence lengths are too uniform (low burstiness). Mix short, "
                "punchy lines with longer ones."
            ),
            severity=severity,
            examples=[f"burstiness={burstiness:.2f}"],
        ),
        burstiness,
    )


def _detect_adverbs(text: str) -> Finding | None:
    toks = words(text)
    if len(toks) < 30:
        return None
    ly = [w for w in toks if w.endswith("ly") and len(w) > 4]
    per_100 = 100 * len(ly) / len(toks)
    if per_100 <= 4.0:
        return None
    severity = min(0.15, (per_100 - 4.0) * 0.03)
    return Finding(
        category="excessive_exposition",
        detail=(
            f"High adverb density ({per_100:.1f} per 100 words). Prefer strong "
            "verbs and concrete detail over -ly adverbs and telling."
        ),
        severity=severity,
        examples=sorted(set(ly))[:8],
    )


_FUNCTIONAL_WORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at",
    "for", "with", "as", "it", "he", "she", "they", "was", "were", "is",
    "that", "this", "her", "his", "their",
}


def _is_functional(phrase: str) -> bool:
    toks = phrase.split()
    return all(t in _FUNCTIONAL_WORDS for t in toks)


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #
def analyze(text: str) -> StyleReport:
    sentences = split_sentences(text)
    lengths = [len(words(s)) for s in sentences]
    word_count = len(words(text))

    findings: list[Finding] = []
    for f in (
        _detect_ai_phrases(text),
        _detect_repeated_phrases(sentences, text),
        _detect_adverbs(text),
    ):
        if f:
            findings.append(f)

    opener_finding, opener_ratio = _detect_opener_repetition(sentences)
    if opener_finding:
        findings.append(opener_finding)

    transition_finding, transition_density = _detect_transitions(sentences)
    if transition_finding:
        findings.append(transition_finding)

    burst_finding, burstiness = _detect_low_burstiness(lengths)
    if burst_finding:
        findings.append(burst_finding)

    human_score = max(0.0, 1.0 - sum(f.severity for f in findings))

    metrics = {
        "word_count": word_count,
        "sentence_count": len(sentences),
        "mean_sentence_length": round(statistics.mean(lengths), 2) if lengths else 0,
        "burstiness": round(burstiness, 3),
        "opener_repetition": round(opener_ratio, 3),
        "transition_density": round(transition_density, 3),
    }

    return StyleReport(
        human_score=round(human_score, 3), metrics=metrics, findings=findings
    )
