"""topframe: a tiny AI-text detector and rule-based humanizer.

Public API::

    from topframe import detect, humanize

    detect(text)               -> {"score": 74.2, "verdict": "leaning AI", ...}
    humanize(text, "strong")   -> {"text": "...", "changes": {...}}
"""

from .detect import detect
from .humanize import humanize

__version__ = "0.1.0"
__all__ = ["detect", "humanize", "__version__"]