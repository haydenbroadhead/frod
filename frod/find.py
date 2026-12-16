"""Find in page: ctrl+f opens a bar under the document that highlights every match.

`Finder` does the searching and highlighting over a `Markdown` widget's blocks;
`FindBar` is the input that drives it. Matching is plain text, case ignored, block by
block: a match can't span two paragraphs. Tables aren't searched.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.content import Content
from textual.message import Message
from textual.widgets import Input, Label
from textual.widgets._markdown import MarkdownBlock, MarkdownTable

MATCH = "black on #e5c07b"
"""How every match is drawn."""

CURRENT = "black on #ff8c00 bold"
"""How the match being looked at is drawn."""


@dataclass
class Match:
    """One place the text was found."""

    block: MarkdownBlock
    start: int
    end: int

    @property
    def line(self) -> int:
        """The match's line within its block, counting only hard line breaks."""
        return self.block._content.plain[: self.start].count("\n")


class Finder:
    """Searches a Markdown widget and highlights what it finds."""

    def __init__(self) -> None:
        self.matches: list[Match] = []
        self.index = 0
        """The match being looked at."""
        self._originals: dict[MarkdownBlock, Content] = {}
        """Blocks drawn with highlights, and their content before that."""

    @property
    def current(self) -> Match | None:
        """The match being looked at, if there are any."""
        return self.matches[self.index] if self.matches else None

    def search(self, markdown, text: str) -> None:
        """Find `text` in the document and highlight it, the first match current."""
        self.clear()
        if not text:
            return
        # A regex rather than casefold(): offsets must stay those of the text as shown.
        needle = re.compile(re.escape(text), re.IGNORECASE)
        for block in markdown.query(MarkdownBlock):
            if any(isinstance(node, MarkdownTable) for node in block.ancestors_with_self):
                continue
            for found in needle.finditer(block._content.plain):
                self.matches.append(Match(block, found.start(), found.end()))
        self._paint()

    def step(self, by: int) -> Match | None:
        """Make the next (1) or previous (-1) match current, wrapping round."""
        if self.matches:
            self.index = (self.index + by) % len(self.matches)
            self._paint()
        return self.current

    def clear(self) -> None:
        """Remove every highlight."""
        for block, content in self._originals.items():
            if block.is_attached:
                block.set_content(content)
        self._originals.clear()
        self.matches = []
        self.index = 0

    def _paint(self) -> None:
        for match in self.matches:
            # The first paint keeps each block's own content, to put back on clear().
            self._originals.setdefault(match.block, match.block._content)
        drawn: dict[MarkdownBlock, Content] = dict(self._originals)
        for index, match in enumerate(self.matches):
            style = CURRENT if index == self.index else MATCH
            drawn[match.block] = drawn[match.block].stylize(style, match.start, match.end)
        for block, content in drawn.items():
            block.set_content(content)


class FindBar(Horizontal):
    """The find input, a row under the document while open."""

    DEFAULT_CSS = """
    FindBar {
        height: 1;
        display: none;
        background: $panel;
    }

    FindBar.-open {
        display: block;
    }

    FindBar Input, FindBar Input:focus {
        width: 1fr;
        height: 1;
        border: none;
        padding: 0 1;
        background: $panel;
    }

    FindBar Label {
        padding: 0 1;
    }

    FindBar #count {
        width: auto;
        padding: 0 2;
        color: $text-muted;
    }
    """

    BINDINGS = [
        Binding("escape", "close", "Close find", show=False),
        Binding("down", "step(1)", "Next", show=False),
        Binding("up,shift+enter", "step(-1)", "Previous", show=False),
    ]

    class Changed(Message):
        """The text to find changed."""

        def __init__(self, text: str) -> None:
            super().__init__()
            self.text = text

    class Step(Message):
        """Look at the next (1) or previous (-1) match."""

        def __init__(self, by: int) -> None:
            super().__init__()
            self.by = by

    class Closed(Message):
        """The bar was closed: highlights should go."""

    def compose(self) -> ComposeResult:
        yield Label("Find:", id="prompt")
        yield Input(placeholder="Enter next, ↑ previous, Esc close")
        yield Label("", id="count")

    def open(self) -> None:
        """Show the bar and put the cursor in it, the last search still there."""
        self.add_class("-open")
        (find := self.query_one(Input)).focus()
        find.select_all()
        if find.value:
            self.post_message(self.Changed(find.value))

    def count(self, current: int | None, total: int) -> None:
        """Show where in the matches we are."""
        text = self.query_one(Input).value
        self.query_one("#count", Label).update(
            "" if not text else "No matches" if not total else f"{(current or 0) + 1} of {total}"
        )

    def on_input_changed(self, event: Input.Changed) -> None:
        event.stop()
        self.post_message(self.Changed(event.value))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.post_message(self.Step(1))

    def action_step(self, by: int) -> None:
        self.post_message(self.Step(by))

    def action_close(self) -> None:
        self.remove_class("-open")
        self.post_message(self.Closed())
