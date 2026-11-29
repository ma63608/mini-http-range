"""Parse and normalize HTTP Range and Content-Range header values."""

from .core import (
    RangeError,
    ByteRange,
    parse_range,
    parse_content_range,
    normalize_range,
)

__all__ = [
    "RangeError",
    "ByteRange",
    "parse_range",
    "parse_content_range",
    "normalize_range",
]
