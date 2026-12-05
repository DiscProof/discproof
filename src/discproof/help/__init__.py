"""The user guide, shipped inside the app.

``guide.html`` is one self-contained page (styles, fonts and screenshots embedded) built from
docs/user by ``tools/build_manual.py --package``. It is committed, because the RPM is built from
a ``git archive`` of the repo. It is opened in the desktop's browser as a local file, so it
works offline.
"""

from __future__ import annotations

from pathlib import Path

GUIDE = Path(__file__).resolve().parent / "guide.html"
#: The same guide on the web, for a checkout where it hasn't been built.
ONLINE = "https://ericstager.com/discproof/guide/"


def guide_url() -> str:
    """The bundled guide as a file:// URL, or the online copy if it's missing."""
    return GUIDE.as_uri() if GUIDE.is_file() else ONLINE
