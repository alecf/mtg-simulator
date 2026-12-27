"""Card definitions from Oracle text, for cards whose every line is understood."""

from . import rules as rules
from .parse import Parser, Refused

__all__ = ["Parser", "Refused"]
