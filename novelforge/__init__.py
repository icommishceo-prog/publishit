"""NovelForge — automated novel production in a natural, human writing style.

Typical use::

    from novelforge import NovelProject

    project = NovelProject.create(genre="mystery", num_chapters=8)
    chapter = project.produce_chapter(1)      # write + revise + humanize
    review = project.review()
    review.approve(1)                          # author keeps it...
    review.edit_chapter(1, edited_text)        # ...or edits; memory updates

Runs fully offline on a deterministic mock backend when no ANTHROPIC_API_KEY is
set, so the entire pipeline is testable without network access.
"""
from .config import GENRES, Settings
from .llm import LLMClient
from .memory import StoryMemory
from .models import StoryBible, StoryConcept
from .pipeline import NovelProject
from .review import AuthorReview

__version__ = "0.1.0"

__all__ = [
    "NovelProject",
    "AuthorReview",
    "StoryMemory",
    "StoryBible",
    "StoryConcept",
    "LLMClient",
    "Settings",
    "GENRES",
]
