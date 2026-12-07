"""Detection and removal of AI-writing patterns, plus human-like variation."""
from .ai_patterns import Finding, StyleReport, analyze
from .variation import Humanizer, humanize

__all__ = ["Finding", "StyleReport", "analyze", "Humanizer", "humanize"]
