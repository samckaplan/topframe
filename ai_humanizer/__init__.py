"""ai-humanizer: a rule-based humanizer for prose.

Detection lives in its own project (topframe-detect) on purpose: a rewriter
should not be graded by the same logic it optimises.

Public API::

    from ai_humanizer import humanize

    humanize(text, "strong")   -> {"text": "...", "changes": {...}}
"""

from .humanize import humanize

__version__ = "0.3.0"
__all__ = ["humanize", "__version__"]


class LocalModelError(Exception):
    """An actionable inference or runtime error."""

    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status
