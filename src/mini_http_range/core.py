"""Core parsing logic for HTTP Range and Content-Range header fields.

This module implements a deliberately small subset of RFC 7233: the byte-range
forms that appear in practice.  We normalize every accepted header into a list
of absolute, inclusive byte intervals ``(start, end)`` with ``start <= end``.

Why normalize?  HTTP allows several equivalent spellings (``bytes=0-``,
``bytes=-500``, ``bytes=0-499, 1000-``).  Downstream code should not have to
re-implement the arithmetic for each spelling, so we resolve them once here.

Design decisions:

* ``parse_range`` returns ``None`` for a syntactically invalid header rather
  than raising, because the HTTP specification says a server MUST ignore a
  malformed ``Range`` header and serve the full representation.  Callers who
  want strictness can call ``normalize_range`` directly, which raises.
* We treat ``bytes=0-0,-1`` as two intervals, not as a single one, because the
  spec defines each byte-range-spec independently.
* We do not attempt to coalesce overlapping or adjacent intervals.  The caller
  may do that; preserving the client's ordering is more faithful.
* ``parse_content_range`` accepts the ``bytes */length`` form and returns
  ``(None, None, length)`` for it, since there is no concrete interval.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple


class RangeError(ValueError):
    """Raised when a header value is syntactically invalid."""


# A byte-range-spec is ``first-last`` or ``first-`` or ``-suffix``.
# We deliberately keep the regex permissive and do the semantic checks in
# Python so that error messages can be specific.
_RANGE_RE = re.compile(
    r"^bytes\s*=\s*(?P<specs>.+)$",
    re.IGNORECASE,
)

_SPEC_RE = re.compile(
    r"^\s*(?P<first>\d*)\s*-\s*(?P<last>\d*)\s*$"
)

_CONTENT_RANGE_RE = re.compile(
    r"^bytes\s+(?P<first>\d+)-(?P<last>\d+)/(?P<complete>\d+|\*)\s*$",
    re.IGNORECASE,
)

_UNSATISFIED_RE = re.compile(
    r"^bytes\s+\*/(?P<complete>\d+)\s*$",
    re.IGNORECASE,
)

ByteRange = Tuple[int, int]


def _parse_spec(spec: str, complete_length: Optional[int]) -> ByteRange:
    """Turn one byte-range-spec into an absolute interval.

    ``complete_length`` is the size of the full representation when known.
    It is required for the ``-suffix`` form; if it is unknown we cannot
    resolve the suffix and raise ``RangeError``.
    """
    m = _SPEC_RE.match(spec)
    if not m:
        raise RangeError(f"invalid byte-range-spec: {spec!r}")

    first_s = m.group("first")
    last_s = m.group("last")

    if first_s == "" and last_s == "":
        raise RangeError(f"byte-range-spec has no bounds: {spec!r}")

    if first_s == "":
        # suffix-byte-range-spec: ``-N`` means the final N bytes.
        suffix = int(last_s)
        if suffix == 0:
            # RFC 7233: a suffix of zero is unsatisfiable, not an error.
            raise RangeError("suffix length of zero is unsatisfiable")
        if complete_length is None:
            raise RangeError(
                "cannot resolve suffix range without a known complete length"
            )
        if complete_length == 0:
            raise RangeError("cannot resolve suffix range for an empty representation")
        if suffix >= complete_length:
            return (0, complete_length - 1)
        return (complete_length - suffix, complete_length - 1)

    first = int(first_s)

    if last_s == "":
        # ``N-`` means from N to the end.  If the length is unknown we cannot
        # give an absolute end, so we signal that with -1 as the sentinel.
        # Callers who need a concrete interval must supply complete_length.
        if complete_length is None:
            return (first, -1)
        if first >= complete_length:
            raise RangeError("range starts beyond the end of the representation")
        return (first, complete_length - 1)

    last = int(last_s)
    if first > last:
        raise RangeError(f"range start {first} is after end {last}")
    if complete_length is not None:
        if first >= complete_length:
            raise RangeError("range starts beyond the end of the representation")
        if last >= complete_length:
            last = complete_length - 1
    return (first, last)


def normalize_range(header: str, complete_length: Optional[int] = None) -> List[ByteRange]:
    """Parse a ``Range`` header and return absolute inclusive intervals.

    Raises ``RangeError`` for anything that is not a valid ``bytes`` range.
    The ``complete_length`` argument is the size of the full representation;
    it is required to resolve suffix ranges and open-ended ranges.
    """
    if not isinstance(header, str):
        raise RangeError("header must be a string")

    m = _RANGE_RE.match(header)
    if not m:
        raise RangeError(f"not a bytes range: {header!r}")

    specs = m.group("specs")
    if not specs.strip():
        raise RangeError("empty range set")

    result: List[ByteRange] = []
    for raw in specs.split(","):
        spec = raw.strip()
        if not spec:
            raise RangeError("empty byte-range-spec in range set")
        result.append(_parse_spec(spec, complete_length))

    if not result:
        raise RangeError("no byte-range-specs found")
    return result


def parse_range(header: str, complete_length: Optional[int] = None) -> Optional[List[ByteRange]]:
    """Parse a ``Range`` header, returning ``None`` if it is malformed.

    This is the forgiving entry point: per RFC 7233, a server that receives a
    malformed ``Range`` header should ignore it and return the full
    representation.  ``None`` signals exactly that.
    """
    try:
        return normalize_range(header, complete_length)
    except RangeError:
        return None


def parse_content_range(header: str) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """Parse a ``Content-Range`` header.

    Returns ``(first, last, complete_length)``.  For the unsatisfied form
    ``bytes */N``, ``first`` and ``last`` are ``None``.  For a valid range,
    ``first`` and ``last`` are inclusive absolute offsets.

    Raises ``RangeError`` if the header does not match either accepted form.
    """
    if not isinstance(header, str):
        raise RangeError("header must be a string")

    m = _CONTENT_RANGE_RE.match(header)
    if m:
        first = int(m.group("first"))
        last = int(m.group("last"))
        if first > last:
            raise RangeError(f"content-range start {first} is after end {last}")
        complete_s = m.group("complete")
        complete = None if complete_s == "*" else int(complete_s)
        return (first, last, complete)

    m = _UNSATISFIED_RE.match(header)
    if m:
        return (None, None, int(m.group("complete")))

    raise RangeError(f"invalid Content-Range: {header!r}")
