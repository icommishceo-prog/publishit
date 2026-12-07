"""Command-line interface for NovelForge.

Examples
--------
    # Start a new novel (writes a project file under ./projects)
    novelforge new --genre mystery --chapters 8 --seed 7

    # Produce (write + revise + humanize) chapters for author review
    novelforge write projects/the-quiet-after.novel.json --chapter 1
    novelforge write projects/the-quiet-after.novel.json --all

    # Inspect a chapter and its human-likeness score
    novelforge show projects/the-quiet-after.novel.json --chapter 1

    # Author actions
    novelforge approve projects/the-quiet-after.novel.json --chapter 1
    novelforge analyze projects/the-quiet-after.novel.json --chapter 1

    # Export the manuscript
    novelforge export projects/the-quiet-after.novel.json -o book.md
"""
from __future__ import annotations

import argparse
import sys

from .config import GENRES, Settings
from .humanize import analyze
from .pipeline import NovelProject


def _new(args) -> int:
    settings = Settings.from_env()
    project = NovelProject.create(
        genre=args.genre,
        seed_idea=args.idea,
        cast_size=args.cast,
        num_chapters=args.chapters,
        settings=settings,
        seed=args.seed,
    )
    c = project.memory.bible.concept
    backend = "mock (offline)" if project.llm.is_mock else settings.model
    print(f"Created '{c.title}' — {c.genre}")
    print(f"  logline: {c.logline}")
    print(f"  cast: {', '.join(ch.name for ch in project.memory.bible.characters)}")
    print(f"  chapters outlined: {len(project.memory.bible.chapter_outlines)}")
    print(f"  backend: {backend}")
    print(f"  saved to: {project.memory.path}")
    return 0


def _write(args) -> int:
    project = NovelProject.load(args.project)
    if args.all:
        chapters = project.produce_all(revise=not args.no_revise)
    else:
        chapters = [project.produce_chapter(args.chapter, revise=not args.no_revise)]
    for ch in chapters:
        score = f"{ch.human_score:.2f}" if ch.human_score is not None else "n/a"
        print(f"Chapter {ch.number}: {ch.title}  [human_score={score}, {len(ch.text.split())} words]")
    return 0


def _show(args) -> int:
    project = NovelProject.load(args.project)
    view = project.review().present(args.chapter)
    print(f"# Chapter {view.number}: {view.title}")
    print(f"# human_score={view.human_score}  approved={view.approved}\n")
    print(view.text)
    if view.revision_notes:
        print("\n--- revision notes ---")
        for n in view.revision_notes:
            print(n)
    return 0


def _approve(args) -> int:
    project = NovelProject.load(args.project)
    view = project.review().approve(args.chapter)
    print(f"Approved chapter {view.number}: {view.title}")
    return 0


def _analyze(args) -> int:
    project = NovelProject.load(args.project)
    ch = project.memory.chapter(args.chapter)
    if not ch:
        print(f"Chapter {args.chapter} not generated yet.", file=sys.stderr)
        return 1
    report = analyze(ch.text)
    print(f"human_score: {report.human_score}")
    print("metrics:")
    for k, v in report.metrics.items():
        print(f"  {k}: {v}")
    if report.findings:
        print("findings:")
        for f in report.findings:
            print(f"  [{f.category}] {f.detail}")
    else:
        print("findings: none — reads clean")
    return 0


def _export(args) -> int:
    project = NovelProject.load(args.project)
    text = project.manuscript(approved_only=args.approved_only)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"Wrote manuscript to {args.output}")
    else:
        print(text)
    return 0


def _genres(args) -> int:
    for g, themes in GENRES.items():
        print(f"{g}: {', '.join(themes)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="novelforge", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    n = sub.add_parser("new", help="Start a new novel project")
    n.add_argument("--genre", choices=list(GENRES), default=None)
    n.add_argument("--idea", default=None, help="Optional seed idea")
    n.add_argument("--cast", type=int, default=4, help="Number of characters")
    n.add_argument("--chapters", type=int, default=8)
    n.add_argument("--seed", type=int, default=None, help="RNG seed for reproducible scaffolds")
    n.set_defaults(func=_new)

    w = sub.add_parser("write", help="Write + revise chapters")
    w.add_argument("project")
    w.add_argument("--chapter", type=int, default=1)
    w.add_argument("--all", action="store_true")
    w.add_argument("--no-revise", action="store_true", help="Skip the revision pipeline")
    w.set_defaults(func=_write)

    s = sub.add_parser("show", help="Print a chapter")
    s.add_argument("project")
    s.add_argument("--chapter", type=int, required=True)
    s.set_defaults(func=_show)

    a = sub.add_parser("approve", help="Approve a chapter")
    a.add_argument("project")
    a.add_argument("--chapter", type=int, required=True)
    a.set_defaults(func=_approve)

    an = sub.add_parser("analyze", help="Show the AI-pattern / human-likeness report")
    an.add_argument("project")
    an.add_argument("--chapter", type=int, required=True)
    an.set_defaults(func=_analyze)

    e = sub.add_parser("export", help="Export the manuscript as Markdown")
    e.add_argument("project")
    e.add_argument("-o", "--output", default=None)
    e.add_argument("--approved-only", action="store_true")
    e.set_defaults(func=_export)

    g = sub.add_parser("genres", help="List built-in genres and themes")
    g.set_defaults(func=_genres)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
