# publishit — NovelForge

A fully automated novel production system that writes complete novels while
maintaining a natural, **human** writing style. You generate a concept, the
system builds the story bible, outlines, drafts, and revises every chapter —
and your job is to *review and edit*, not to write first drafts.

> **Success metric:** readers should perceive the book as written by a human
> author, not an AI. NovelForge treats that as a measurable target: every
> chapter is scored for AI-writing tells and revised until it reads human.

---

## How it works

```
concept  →  story bible  →  outlines  →  draft  →  revise (6 stages)  →  author review
            (characters,    (chapters,            ┌───────────────────────────────┐
             arcs, world,    scenes,              │ style · consistency · voice    │
             relationships,  dialogue,            │ pacing · continuity · humanize │
             timeline)       conflict, twists)    └───────────────────────────────┘
                                                            │
                                          author approves / edits / rewrites
                                                            │
                                          story memory updates automatically
                                          → future chapters stay consistent
```

Every step writes to a single JSON **story memory** file, so the project is
resumable and each chapter is generated with full knowledge of everything
established so far.

### The six revision stages (`novelforge/revision/`)
1. **Style** — line-level prose polish, voice & tone consistency
2. **Consistency** — reconcile against established facts and world rules
3. **Character voice** — every line sounds like the right character
4. **Pacing** — vary rhythm; break up uniform sentence lengths
5. **Continuity** — extract on-page facts into memory for later chapters
6. **AI-pattern removal & human variation** — see below

### Making it read human (`novelforge/humanize/`)
This is the measurable core, and it's **deterministic** (not just a prompt):

- **`ai_patterns.analyze(text)`** scores prose `0..1` and reports concrete
  findings: overused AI clichés, repeated phrases, generic/predictable
  transitions, repetitive sentence openers, uniform sentence length (low
  "burstiness"), and over-exposition (adverb density).
- **`variation.Humanizer`** applies safe, surgical edits — replacing clichés
  and thinning mechanical transitions — and works fully offline.
- When a real model is available, a **guided rewrite** targets the remaining
  findings and introduces human-like variation (sentence-length diversity,
  imperfect dialogue rhythm, character-specific vocabulary, regional speech,
  emotional subtext). The rewrite is kept only if it actually raises the score.

---

## Install

```bash
pip install -e .          # or: pip install -r requirements.txt
```

> New to the project or on Windows? See **[docs/RUNNING.md](docs/RUNNING.md)**
> for a clean-machine, step-by-step setup and run guide for **Windows 11** and
> **Linux**.

### Claude API key (optional but recommended)
Real chapter generation uses the Claude API (`claude-opus-4-8`, adaptive
thinking, streaming).

```bash
export ANTHROPIC_API_KEY=sk-ant-...
# optional: export NOVELFORGE_MODEL=claude-opus-4-8
```

**Without a key**, NovelForge runs on a deterministic **mock backend** so the
entire pipeline still works (and the test suite passes) offline. The mock prose
is a rough placeholder used only to exercise the system — the human-quality
prose comes from the real model.

---

## Usage (CLI)

```bash
# 1. Start a novel (writes ./projects/<slug>.novel.json)
novelforge new --genre mystery --chapters 8 --seed 7

# 2. Produce chapters (write → revise → humanize) for review
novelforge write projects/the-long-way-home.novel.json --chapter 1
novelforge write projects/the-long-way-home.novel.json --all

# 3. Inspect a chapter and its human-likeness report
novelforge show    projects/the-long-way-home.novel.json --chapter 1
novelforge analyze projects/the-long-way-home.novel.json --chapter 1

# 4. Author actions, then export
novelforge approve projects/the-long-way-home.novel.json --chapter 1
novelforge export  projects/the-long-way-home.novel.json -o book.md

novelforge genres        # list built-in genres + themes
```

## Usage (library)

```python
from novelforge import NovelProject

project = NovelProject.create(genre="mystery", num_chapters=8, seed=7)

chapter = project.produce_chapter(1)        # write + revise + humanize
print(chapter.human_score)                  # e.g. 0.95

review = project.review()
review.present(1)                            # see text + score + notes
review.approve(1)                            # keep it, or...
review.edit_chapter(1, edited_text)          # ...edit — memory auto-updates
review.rewrite_section(1, old, new)          # rewrite a passage
review.modify_character_decision(1, "Mara", "refuses to leave town")

print(project.manuscript())                  # full book as Markdown
```

The author can edit any chapter, approve/reject, rewrite sections, and override
character decisions. **Every edit refreshes story memory** (continuity facts +
human score) so subsequent chapters remain consistent with the author's changes.

---

## Project layout

```
novelforge/
  config.py        genres/themes catalog, settings
  models.py        story-bible dataclasses + JSON (de)serialization
  llm.py           Claude API client + offline mock backend
  memory.py        StoryMemory: persistent bible + chapters + continuity
  concept.py       concept generation
  bible.py         characters, arcs, relationships, world, timeline
  outline.py       chapter/scene outlines, dialogue plans, conflict, twists
  writer.py        chapter drafting against full context
  humanize/        AI-pattern detection (ai_patterns) + humanization (variation)
  revision/        the six revision stages + pipeline
  review.py        author approval/editing + memory updates
  pipeline.py      NovelProject — end-to-end orchestration
  cli.py           command-line interface
tests/             pytest suite (runs offline on the mock backend)
```

## Tests

```bash
pip install pytest
pytest -q
```
