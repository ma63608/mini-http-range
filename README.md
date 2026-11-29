# mini-http-range

Parse and normalize the `Range` and `Content-Range` HTTP header fields into absolute byte intervals.

```python
from mini_http_range import parse_range, parse_content_range

# Resolve a Range header against a known representation length.
parse_range("bytes=0-499", 1000)          # [(0, 499)]
parse_range("bytes=500-", 1000)           # [(500, 999)]
parse_range("bytes=-500", 1000)           # [(500, 999)]
parse_range("bytes=0-0,-1", 1000)         # [(0, 0), (999, 999)]

# Without a length, open-ended ranges keep a -1 sentinel for the end.
parse_range("bytes=500-")                 # [(500, -1)]

# Malformed headers are ignored by returning None.
parse_range("bytes=abc", 1000)            # None

# Content-Range parsing returns (first, last, complete_length).
parse_content_range("bytes 0-499/1000")   # (0, 499, 1000)
parse_content_range("bytes */1000")       # (None, None, 1000)
```

## Why this exists

HTTP range headers are deceptively simple to read and surprisingly easy to get
wrong.  The same logical request can be written as `bytes=0-499`, `bytes=-500`,
or `bytes=0-`, and a server that only handles one spelling will silently serve
the wrong bytes.  This library resolves every accepted spelling into the same
absolute, inclusive `(start, end)` pair so that downstream code never has to
re-implement the arithmetic.

The trade-off is strictness.  `parse_range` returns `None` for anything it
does not recognise, because RFC 7233 says a server must ignore a malformed
`Range` header and serve the full representation.  If you want an exception
instead, call `normalize_range` directly.  We also do not merge overlapping or
adjacent intervals: the client's ordering is preserved, and coalescing is left
to the caller.

## The awkward edge

Open-ended ranges such as `bytes=500-` cannot be resolved to an absolute end
without knowing the size of the full representation.  When you call
`parse_range` without a `complete_length`, those intervals come back with `-1`
as the end sentinel.  If you need a concrete end, pass the length; otherwise
be prepared to interpret `-1` yourself.  Suffix ranges such as `bytes=-500`
are stricter: they raise `RangeError` when no length is supplied, because the
suffix cannot be placed without one.
