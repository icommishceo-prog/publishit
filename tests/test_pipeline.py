from novelforge.config import Settings
from novelforge.pipeline import NovelProject


def _project(tmp_path, **kwargs):
    settings = Settings(use_mock=True, project_root=str(tmp_path))
    return NovelProject.create(settings=settings, seed=42, **kwargs)


def test_create_builds_full_bible(tmp_path):
    project = _project(tmp_path, genre="mystery", cast_size=4, num_chapters=6)
    bible = project.memory.bible
    assert bible.concept.title
    assert len(bible.characters) == 4
    assert len(bible.chapter_outlines) == 6
    # Each character has a voice signature and an arc.
    for c in bible.characters:
        assert c.speech_style
        assert c.arc
    # Project persisted.
    assert project.memory.path and project.memory.path.endswith(".novel.json")


def test_produce_chapter_writes_and_revises(tmp_path):
    project = _project(tmp_path, num_chapters=3)
    ch = project.produce_chapter(1)
    assert ch.number == 1
    assert len(ch.text.split()) > 20
    assert ch.human_score is not None
    assert any("humanize" in n for n in ch.revision_notes)


def test_revision_removes_ai_tells(tmp_path):
    project = _project(tmp_path, num_chapters=2)
    outline = project.memory.bible.outline_for(1)
    from novelforge import writer
    draft = writer.write_chapter(project.llm, project.memory, outline)
    ch = project.produce_chapter(1)
    # The mock draft deliberately contains stock phrasing; revision should cut it.
    assert "it is important to note" in draft.lower()
    assert "it is important to note" not in ch.text.lower()


def test_revision_does_not_lower_score(tmp_path):
    from novelforge import writer
    from novelforge.humanize import analyze

    project = _project(tmp_path, num_chapters=2)
    outline = project.memory.bible.outline_for(1)
    draft = writer.write_chapter(project.llm, project.memory, outline)
    ch = project.produce_chapter(1)
    assert ch.human_score >= analyze(draft).human_score


def test_continuity_recorded_after_production(tmp_path):
    project = _project(tmp_path, num_chapters=3)
    project.produce_chapter(1)
    assert project.memory.continuity_log  # facts captured for later chapters


def test_author_edit_updates_memory(tmp_path):
    project = _project(tmp_path, num_chapters=2)
    project.produce_chapter(1)
    review = project.review()
    before = len(project.memory.continuity_log)
    review.edit_chapter(1, "Mara burned the letter and never told Cole. The room went cold.")
    after = len(project.memory.continuity_log)
    assert after >= before
    assert project.memory.chapter(1).version == 2


def test_author_approve_and_reject(tmp_path):
    project = _project(tmp_path, num_chapters=2)
    project.produce_chapter(1)
    review = project.review()
    review.approve(1)
    assert project.memory.chapter(1).approved is True
    review.reject(1, "pacing drags")
    assert project.memory.chapter(1).approved is False
    assert any("rejected" in n for n in project.memory.chapter(1).revision_notes)


def test_modify_character_decision_binds_memory(tmp_path):
    project = _project(tmp_path, num_chapters=2)
    project.produce_chapter(1)
    review = project.review()
    review.modify_character_decision(1, "Mara", "refuses to leave town")
    assert any("Mara" in f and "refuses to leave town" in f
               for f in project.memory.continuity_log)
    assert project.memory.chapter(1).approved is False


def test_rewrite_section(tmp_path):
    project = _project(tmp_path, num_chapters=2)
    project.produce_chapter(1)
    review = project.review()
    text = project.memory.chapter(1).text
    snippet = text.split(".")[0] + "."
    review.rewrite_section(1, snippet, "A new opening line.")
    assert "A new opening line." in project.memory.chapter(1).text


def test_manuscript_export(tmp_path):
    project = _project(tmp_path, num_chapters=2)
    project.produce_all()
    md = project.manuscript()
    assert md.startswith("# ")
    assert "## Chapter 1" in md and "## Chapter 2" in md


def test_save_load_roundtrip_via_project(tmp_path):
    project = _project(tmp_path, num_chapters=2)
    project.produce_chapter(1)
    path = project.memory.path
    reopened = NovelProject.load(path, settings=Settings(use_mock=True))
    assert reopened.memory.chapter(1).text == project.memory.chapter(1).text
