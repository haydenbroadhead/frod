"""Where a link in a document goes: worked out once for a click and for a hover.

`resolve` turns a link's href into what Frod will do with it, relative to the
page it sits on; `describe` turns that into the hover tooltip; and
`href_at` finds the link, if any, under the mouse.
"""

from __future__ import annotations

from ast import literal_eval
from os.path import normpath
from pathlib import Path

from httpx import URL
from rich.style import Style

from .utility import is_likely_url, maybe_markdown


class Anchor(str):
    """A link to a heading in the page it is on, without its leading `#`."""


Target = Path | URL | Anchor | None
"""Where a link goes; None when Frod can't work it out."""


def resolve(href: str, current: Path | URL | None) -> Target:
    """Where a link goes.

    Args:
        href: The link as written in the document.
        current: The location of the document the link is in.

    Returns:
        A URL, a file (relative links are taken from the document's own
        directory), an anchor in this page, or None if none of those fit.
    """
    if is_likely_url(href):
        return URL(href)
    if isinstance(current, URL):
        return current.copy_with().join(href)
    if (local := Path(href)).exists():
        return local
    if isinstance(current, Path) and (local := current.parent / href).absolute().exists():
        return local
    if href.startswith("#"):
        return Anchor(href[1:])
    return None


def describe(target: Target, href: str) -> str:
    """The tooltip for a link: an icon for the kind of target, then the target itself.

    📄 Markdown (opens in Frod, local or on the web), 🌐 a web page (opens in the
    browser), 📎 any other file (opens in its own app), § a section of this page,
    ⚠ a link Frod can't follow.

    Args:
        target: Where the link goes, from `resolve`.
        href: The link as written, shown when the target can't be worked out.
    """
    if isinstance(target, Anchor):
        return f"§ #{target}"
    if isinstance(target, Path):
        target = Path(normpath(target))  # a relative link leaves `notes/../guides` in the path
    if isinstance(target, (URL, Path)):
        icon = "📄" if maybe_markdown(target) else "🌐" if isinstance(target, URL) else "📎"
        return f"{icon} {target}"
    return f"⚠ {href}"


def href_at(style: Style) -> str | None:
    """The href of the link drawn in `style`, as Textual's Markdown marks it, if any."""
    action = style.meta.get("@click", "")
    if not (isinstance(action, str) and action.startswith("link(") and action.endswith(")")):
        return None
    try:
        href = literal_eval(action[len("link(") : -1])
    except (SyntaxError, ValueError):
        return None
    return href if isinstance(href, str) else None
