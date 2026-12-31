"""Report release differences without loading wheel code."""

from .compare import CheckError, compare

__all__ = ["CheckError", "compare"]
