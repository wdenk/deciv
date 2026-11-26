"""Helpers shared by the resource sources (EIA, MSHA): checked downloads (the xlsx reader lives in core.xlsx).

Not a source itself (no Source subclass), so the registry ignores it.
"""

from __future__ import annotations

import http.client
import urllib.error
from pathlib import Path

from ..core import fetch
from ..core.xlsx import num, xlsx_records, xlsx_rows, xlsx_sheets  # noqa: F401  (re-exported for the sources)


# --- downloads ----------------------------------------------------------------


def download_checked(source, url: str, rel_path: str, *, force: bool = False, magic: bytes | None = None,
                     binary: bool = False, skip_errors: bool = False) -> Path | None:
    """GET `url` via source.download (which already retries 5xx and network errors).

    Returns None when the file is not there: a 403/404/410, an HTML page instead of a file, or a
    body that does not start with `magic` (EIA redirects missing files to an HTML page, which would
    otherwise be cached as a "spreadsheet"); `binary` also rejects a text/html response up front.
    With `skip_errors`, a failure that outlasted the retries also returns None, so callers can
    move on to their next candidate URL.
    """
    try:
        path = source.download(url, rel_path, force=force, expect_binary=binary)
    except fetch.UnexpectedContentError:
        return None
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
        if isinstance(e, urllib.error.HTTPError) and e.code in (403, 404, 410):
            return None
        if not skip_errors:
            raise
        print(f"      {e} – skipping {url}")
        return None
    if magic is not None:
        with open(path, "rb") as f:
            if f.read(len(magic)) != magic:
                print(f"      not a {magic!r} file, discarding {rel_path}")
                fetch.discard(source.id, rel_path)
                return None
    return path
