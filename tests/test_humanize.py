from novelforge.humanize import analyze, humanize
from novelforge.humanize.variation import Humanizer


def test_humanizer_removes_cliches():
    text = "It is important to note that she would delve into the rich tapestry of it."
    result = humanize(text)
    low = result.text.lower()
    assert "it is important to note" not in low
    assert "delve into" not in low
    assert "rich tapestry" not in low
    assert result.changes  # reported what it did


def test_humanizer_improves_score():
    text = (
        "However, the tension was palpable. However, she couldn't help but "
        "delve into the rich tapestry. However, a beacon of hope appeared. "
        "Moreover, time seemed to stand still."
    )
    before = analyze(text).human_score
    after = analyze(humanize(text).text).human_score
    assert after >= before


def test_transition_thinning_keeps_some_variety():
    text = "However, A. However, B. However, C. However, D."
    out = humanize(text).text
    # Not every "However," should survive, but it shouldn't be scrubbed entirely.
    remaining = out.lower().count("however")
    assert 0 < remaining < 4


def test_humanizer_is_deterministic():
    text = "It is important to note that the tension was palpable here."
    a = Humanizer().humanize(text).text
    b = Humanizer().humanize(text).text
    assert a == b


def test_no_double_spaces_after_edits():
    text = "Needless to say, it is important to note that she left."
    out = humanize(text).text
    assert "  " not in out
