from __future__ import annotations

import re
from urllib.parse import quote


def attachment(filename: str) -> dict[str, str]:
    """Return a Content-Disposition header safe for non-ASCII filenames.

    HTTP headers are latin-1; Chinese names must go in RFC 5987 filename*,
    with an ASCII fallback for older clients.
    """
    match = re.search(r"\.[A-Za-z0-9]+$", filename)
    suffix = match.group(0) if match else ""
    fallback = "download" + suffix
    encoded = quote(filename, safe="")
    return {"Content-Disposition": f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{encoded}"}
