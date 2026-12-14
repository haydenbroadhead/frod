"""Frogmouth's look, restored on current Textual: its colours and its Markdown styling.

Textual 1.0 restyled everything Frogmouth was designed against. Frod runs on
current Textual for its mouse selection, so the old look is reinstated here
rather than by pinning Textual back. This module imports only from Textual, so
any part of Frod can use it without an import cycle.
"""

from pathlib import Path

from textual.theme import Theme
from textual.widgets import Markdown as TextualMarkdown
from textual.widgets._markdown import MarkdownH3 as TextualMarkdownH3

from .images import MarkdownParagraph, html_images
from .tasks import MarkdownBulletList, MarkdownOrderedList

# Textual 0.4x's built-in palette, which Frogmouth was designed against. Textual
# 1.0 replaced it with `textual-dark`, which swaps primary and accent among
# others, so every `$accent`/`$primary` in the old styles came out a different
# colour. The values are the old ColorSystem defaults; the surfaces it derived
# from them are given explicitly because Textual 8 derives them differently.
_OLD_PALETTE = dict(
    primary="#004578",
    secondary="#ffa62b",
    warning="#ffa62b",
    error="#ba3c5b",
    success="#4EBF71",
    accent="#0178D4",
    text_alpha=0.87,
)

DARK = Theme(
    name="frogmouth-dark",
    background="#121212",
    surface="#1E1E1E",
    panel="#24292F",
    dark=True,
    **_OLD_PALETTE,
)

LIGHT = Theme(
    name="frogmouth-light",
    background="#EFEFEF",
    surface="#F5F5F5",
    panel="#DCE3E8",
    dark=False,
    **_OLD_PALETTE,
)


def theme_for(light_mode: bool) -> str:
    """The theme name for the configured light/dark mode."""
    return LIGHT.name if light_mode else DARK.name


class MarkdownH3(TextualMarkdownH3):
    """An H3 that hugs its text, so its underline is only as long as the heading."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Textual 1.0 builds every block with expand=True, which beats `width: auto`.
        self.expand = False


class Markdown(TextualMarkdown):
    """Textual's Markdown widget with Frogmouth's look restored.

    Textual 1.0 swapped boxed heading panels for plain coloured headings, green
    bullets for blue, dimmed inline code for orange. The styles below are Textual
    0.43's own DEFAULT_CSS for these blocks.
    """

    DEFAULT_CSS = """
    Markdown {
        padding: 0;
        margin: 0 4 1 4;

        MarkdownHeader {
            margin: 0;
        }

        MarkdownH1 {
            background: $accent-darken-2;
            border: wide $background;
            content-align: center middle;
            padding: 1;
            text-style: bold;
            color: $text;
        }

        MarkdownH2 {
            background: $panel;
            border: wide $background;
            text-align: center;
            padding: 1;
            text-style: bold;
            color: $text;
        }

        MarkdownH3 {
            background: $surface;
            border-bottom: wide $foreground;
            width: auto;
            margin: 1 0 0 0;
            text-style: bold;
            color: $text;
        }

        MarkdownH4 {
            background: transparent;
            text-style: underline;
            color: $text;
            margin: 1 0;
        }

        MarkdownH5 {
            background: transparent;
            text-style: bold;
            color: $text;
            margin: 1 0;
        }

        MarkdownH6 {
            background: transparent;
            text-style: bold;
            color: $text-muted;
            margin: 1 0;
        }

        MarkdownHorizontalRule {
            border-bottom: heavy $primary;
        }

        /* Old $boost was 4% foreground; Textual 1.0 ignores a theme's boost. */
        MarkdownBlockQuote {
            background: $foreground 4%;
            border-left: outer $success;
        }

        MarkdownBullet {
            color: $success;
            text-style: bold;
        }

        MarkdownBlock > .code_inline,
        MarkdownBlock:dark > .code_inline,
        MarkdownBlock:light > .code_inline {
            background: transparent;
            color: $foreground;
            text-style: bold dim;
        }

        MarkdownTable {
            background: $panel;
            border: wide $background;
            margin: 1 0;
            padding: 1 0;
        }

        /* Old Textual drew tables with Rich: no cell grid, tight rows, one rule under the header. */
        MarkdownTableContent {
            keyline: none;
            grid-gutter: 0 0;
        }

        MarkdownTableContent > .header {
            color: $text;
            text-style: bold;
            border-bottom: heavy $foreground 80%;
        }
    }
    """

    # Frogmouth's order: a filled circle at the top level, not Textual 1.0's small dot.
    BULLETS = ["● ", "▪ ", "‣ ", "• ", "⭑ "]

    BLOCKS = {
        **TextualMarkdown.BLOCKS,
        "h3": MarkdownH3,
        "paragraph_open": MarkdownParagraph,
        "bullet_list_open": MarkdownBulletList,
        "ordered_list_open": MarkdownOrderedList,
    }

    def __init__(self, *args, **kwargs) -> None:
        # Textual 1.0 started opening every clicked link in the system browser
        # itself. Frod handles LinkClicked (another .md file opens in the viewer,
        # anchors scroll), so the widget must leave links alone.
        kwargs.setdefault("open_links", False)
        super().__init__(*args, **kwargs)
        self.base: Path | None = None
        """The directory of the document on disk, which image paths are relative to."""
        self.path: Path | None = None
        """The document's file, while one from disk is shown: ticking a task writes to it."""

    def unhandled_token(self, token):
        """HTML blocks with local `<img>` tags are drawn; the rest of HTML is still skipped."""
        return html_images(self, token)

    def update(self, markdown: str):
        """Show some Markdown that isn't from disk, unless load() says otherwise."""
        self.path = None
        return super().update(markdown)

    async def load(self, path: Path) -> None:
        """Load a document from disk, so its images can be found next to it."""
        file = Path(str(path).split("#", 1)[0]).expanduser().resolve()
        self.base = file.parent
        try:
            await super().load(path)
        finally:
            # A later update() (a remote page, the welcome text) has no directory.
            self.base = None
        self.path = file


APP_CSS = """
/* Old Textual painted screens in $surface; Textual 1.0 moved them to $background,
   which also made the H1/H2 boxes' `wide $background` borders vanish. */
Screen {
    background: $surface;
}

* {
    scrollbar-background: $panel-darken-1;
    scrollbar-background-hover: $panel-darken-2;
    scrollbar-background-active: $panel-darken-3;
    scrollbar-color: $primary-lighten-1;
    scrollbar-color-active: $warning-darken-1;
    scrollbar-color-hover: $primary-lighten-1;
    scrollbar-corner-color: $panel-darken-1;
}

Footer, FooterKey, FooterKey .footer-key--description {
    background: $accent;
    color: $text;
}

FooterKey .footer-key--key {
    background: $accent;
    color: $text 70%;
    text-style: bold;
}
"""
"""App-wide styles: everything outside the document that Textual 1.0 restyled."""
