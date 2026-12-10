"""Images in Markdown documents: drawn in the page, opened full size on click.

Textual's Markdown shows an image as a clickable `🖼 (alt)` placeholder, and
drops HTML altogether. Here a paragraph that holds nothing but local images, or
an HTML block with `<img>` tags in it (the usual README logo), is drawn as those
images instead,
with textual-image picking the sharpest method the terminal offers (Kitty
graphics, Sixel, or coloured half-blocks). Anything else (an image mid-sentence,
a remote URL, a file that isn't there) keeps the placeholder, which stays
clickable.

This module imports only from Textual and textual-image, so any part of Frod
can use it without an import cycle.
"""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from webbrowser import open as open_url

from markdown_it.token import Token
from textual.app import ComposeResult
from PIL import Image as PILImage
from textual.events import Click, Resize
from textual.widget import Widget
from textual.widgets._markdown import MarkdownBlock
from textual.widgets._markdown import MarkdownParagraph as TextualMarkdownParagraph

# textual-image asks the terminal which graphics it supports when imported, and
# that has to happen before Textual takes over the terminal: this module is
# imported at startup, ahead of the app running.
from textual_image._terminal import get_cell_size
from textual_image.widget import Image as TerminalImage

# Whitespace between images on their own lines still counts as "only images".
_FILLER = {"softbreak", "hardbreak"}


def _local_image(src: str, base: Path) -> Path | None:
    """The local file an image source names, or None for a URL or a missing file."""
    if not src or "://" in src or src.startswith("data:"):
        return None
    path = (base / unquote(src)).expanduser().resolve()
    return path if path.is_file() else None


def _standalone_images(token: Token, base: Path | None) -> list[tuple[Path, str]] | None:
    """The images a paragraph consists of, or None if it is anything more.

    Args:
        token: The paragraph's inline token.
        base: The directory the document was loaded from, if it came from disk.

    Returns:
        (path, alt text) for each image, or None when the paragraph has other
        content, an image isn't a local file, or the document isn't local.
    """
    if base is None or not token.children:
        return None
    images: list[tuple[Path, str]] = []
    for child in token.children:
        if child.type in _FILLER or (child.type == "text" and not child.content.strip()):
            continue
        if child.type != "image":
            return None
        path = _local_image(str(child.attrs.get("src", "")), base)
        if path is None:
            return None
        images.append((path, child.content or str(child.attrs.get("alt", ""))))
    return images or None


class DocumentImage(Widget):
    """An image in the document; click it to open the file in the system viewer.

    A wrapper rather than a subclass: textual-image picks its widget class by
    terminal at import time, and those classes can't be subclassed generically.
    """

    DEFAULT_CSS = """
    /* Full width, or the auto-sized image inside has nothing to measure against. */
    DocumentImage {
        width: 1fr;
        height: auto;
        pointer: pointer;

        & > Image {
            height: auto;
        }

        &.-centre {
            align-horizontal: center;
        }
    }
    """

    def __init__(self, path: Path, alt: str, width: int | None = None, centre: bool = False) -> None:
        """
        Args:
            path: The image file.
            alt: Its alt text, shown as a tooltip.
            width: A display width in pixels, as an HTML `width` attribute gives.
            centre: Centre it, as `align="center"` asks.
        """
        super().__init__(classes="-centre" if centre else "")
        self.path = path
        self.tooltip = f"{alt}\n\nClick to open" if alt else "Click to open"
        with PILImage.open(path) as image:  # reads the header only
            self._pixel_width = min(image.width, width) if width else image.width

    def compose(self) -> ComposeResult:
        yield TerminalImage(str(self.path))

    def on_resize(self, _: Resize) -> None:
        # Natural size, shrunk to fit the page. textual-image's `width: auto`
        # means "fill the space", which would blow a small icon up to full width;
        # an explicit width with `height: auto` keeps the aspect ratio.
        natural = max(1, round(self._pixel_width / get_cell_size().width))
        image = self.query_one(TerminalImage)
        image.styles.width = min(natural, self.size.width) if self.size.width else natural

    def on_click(self, event: Click) -> None:
        event.stop()
        open_url(self.path.as_uri())


class MarkdownParagraph(TextualMarkdownParagraph):
    """A paragraph that draws itself as images when that's all it holds."""

    def build_from_token(self, token: Token) -> None:
        self._images = _standalone_images(token, getattr(self._markdown, "base", None))
        if self._images is None:
            super().build_from_token(token)
        else:
            self._inline_token = token

    def compose(self) -> ComposeResult:
        for path, alt in self._images or []:
            yield DocumentImage(path, alt)
        yield from super().compose()

    async def _update_from_block(self, block) -> None:
        # The base class copies text across in place, which would leave an image
        # paragraph's images behind; swap the whole block when either side has them.
        if self._images or getattr(block, "_images", None):
            await self.remove()
            await self._markdown.mount(block)
        else:
            await super()._update_from_block(block)


class _ImageTags(HTMLParser):
    """Collects the `<img>` tags in a piece of HTML, and whether any of it asks to be centred."""

    def __init__(self) -> None:
        super().__init__()
        self.images: list[dict[str, str]] = []
        self.centre = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if values.get("align", "").lower() == "center" or tag == "center":
            self.centre = True
        if tag == "img":
            self.images.append(values)


def _pixels(value: str) -> int | None:
    """An HTML width attribute in pixels; a percentage or nonsense counts as none."""
    value = value.strip().removesuffix("px")
    return int(value) if value.isdigit() and int(value) > 0 else None


class HtmlImages(MarkdownBlock):
    """An HTML block's local `<img>` tags, drawn as images."""

    DEFAULT_CSS = """
    HtmlImages {
        height: auto;
        margin: 0 0 1 0;
    }
    """

    def __init__(self, markdown, token: Token, images: list[DocumentImage]) -> None:
        super().__init__(markdown, token)
        self._images = images

    def compose(self) -> ComposeResult:
        yield from self._images


def html_images(markdown, token: Token) -> HtmlImages | None:
    """The block for an HTML token's local images, or None if it has none.

    Args:
        markdown: The Markdown widget the block is for; its `base` is the document's directory.
        token: An unhandled token from the parser.
    """
    base = getattr(markdown, "base", None)
    if token.type not in ("html_block", "html_inline") or base is None:
        return None
    tags = _ImageTags()
    tags.feed(token.content)
    images = [
        DocumentImage(path, tag.get("alt", ""), _pixels(tag.get("width", "")), tags.centre)
        for tag in tags.images
        if (path := _local_image(tag.get("src", ""), base)) is not None
    ]
    return HtmlImages(markdown, token, images) if images else None
