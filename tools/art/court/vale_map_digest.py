"""Vale map record line endings, shared with the editor's standard-library Python."""

from hashlib import sha256


def map_digests(plan):
    """Return LF first for historic survey pins, then CRLF and any distinct raw checkout."""
    lf = plan.replace(b"\r\n", b"\n")
    candidates = (lf, lf.replace(b"\n", b"\r\n"), plan)
    return tuple(sha256(data).hexdigest() for data in dict.fromkeys(candidates))
