from novelforge import bible as bible_mod
from novelforge import concept as concept_mod
from novelforge.llm import LLMClient
from novelforge.config import Settings
from novelforge.memory import StoryMemory
from novelforge.models import Chapter, TimelineEvent


def _mock_llm():
    return LLMClient(Settings(use_mock=True))


def _memory():
    llm = _mock_llm()
    concept = concept_mod.generate_concept(llm, genre="mystery", seed_idea="a test")
    bible = bible_mod.build_bible(llm, concept, cast_size=3)
    return StoryMemory(bible=bible)


def test_roundtrip_serialization(tmp_path):
    mem = _memory()
    mem.upsert_chapter(Chapter(number=1, title="One", text="Some prose.", human_score=0.8))
    mem.add_continuity("Mara has a brother.")
    path = tmp_path / "x.novel.json"
    mem.save(str(path))

    loaded = StoryMemory.load(str(path))
    assert loaded.bible.concept.title == mem.bible.concept.title
    assert len(loaded.bible.characters) == len(mem.bible.characters)
    assert loaded.chapter(1).text == "Some prose."
    assert "Mara has a brother." in loaded.continuity_log
    # Nested dataclasses survive the round trip.
    assert loaded.bible.characters[0].arc[0].label == mem.bible.characters[0].arc[0].label


def test_upsert_replaces_same_number():
    mem = _memory()
    mem.upsert_chapter(Chapter(number=1, text="v1"))
    mem.upsert_chapter(Chapter(number=1, text="v2"))
    assert len(mem.chapters) == 1
    assert mem.chapter(1).text == "v2"


def test_continuity_dedupes():
    mem = _memory()
    mem.add_continuity("fact", "fact", "other")
    assert mem.continuity_log.count("fact") == 1
    assert "other" in mem.continuity_log


def test_context_digest_includes_characters_and_facts():
    mem = _memory()
    mem.add_continuity("The lighthouse is abandoned.")
    digest = mem.context_digest(up_to_chapter=2)
    assert mem.bible.characters[0].name in digest
    assert "The lighthouse is abandoned." in digest


def test_timeline_ordering():
    mem = _memory()
    mem.record_timeline(TimelineEvent(order=5, summary="late"))
    mem.record_timeline(TimelineEvent(order=1, summary="early"))
    assert [e.order for e in mem.bible.timeline] == sorted(e.order for e in mem.bible.timeline)
