from novelforge.humanize import analyze
from novelforge.humanize.ai_patterns import split_sentences, words


HUMAN = (
    "Rain again. Mara watched it bead on the window and slide, and she thought "
    "about nothing in particular, which was its own kind of relief. The kettle "
    "ticked. Somewhere down the hall a door closed, gentle as an apology. She "
    "let the tea go cold. There was time. For once, there was all the time in "
    "the world, and she hated it."
)

AI_SLOP = (
    "However, it is important to note that the tension was palpable. However, "
    "she couldn't help but delve into the rich tapestry of her past. However, a "
    "shiver ran down her spine. Moreover, the air was thick with fear. "
    "Furthermore, time seemed to stand still."
)


def test_human_text_scores_higher_than_ai_text():
    assert analyze(HUMAN).human_score > analyze(AI_SLOP).human_score


def test_ai_phrase_detection():
    report = analyze(AI_SLOP)
    cats = {f.category for f in report.findings}
    assert "ai_phrase" in cats
    assert "predictable_transitions" in cats


def test_repetitive_openers_flagged():
    report = analyze(AI_SLOP)
    assert any(f.category == "repetitive_openers" for f in report.findings)


def test_clean_text_has_no_findings_or_few():
    report = analyze(HUMAN)
    # Human-style prose should pass the bar.
    assert report.passed
    assert "ai_phrase" not in {f.category for f in report.findings}


def test_metrics_present():
    report = analyze(HUMAN)
    for key in ("word_count", "sentence_count", "burstiness", "transition_density"):
        assert key in report.metrics


def test_sentence_and_word_helpers():
    assert len(split_sentences("One. Two! Three?")) == 3
    assert words("The cat, the hat.") == ["the", "cat", "the", "hat"]


def test_empty_text_is_safe():
    report = analyze("")
    assert report.metrics["sentence_count"] == 0
    assert report.human_score == 1.0
