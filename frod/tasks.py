"""Task lists: `- [ ]` and `- [x]` items drawn as boxes you can tick.

markdown-it's `gfm-like` preset leaves the marker in the text. A core rule here
takes it off list items and records the state on the item's token; a bullet
list then draws a box where the bullet would be, a numbered list a box after
the number. Clicking the box flips the
marker in the file on disk, so the tick is still there on the next open.

This module imports only from Textual and markdown-it, so any part of Frod can
use it without an import cycle.
"""

from __future__ import annotations

import re
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.events import Click
from textual.widgets import Markdown
from textual.widgets._markdown import MarkdownBlock, MarkdownBullet, MarkdownListItem
from textual.widgets._markdown import MarkdownBulletList as TextualMarkdownBulletList
from textual.widgets._markdown import MarkdownOrderedList as TextualMarkdownOrderedList

# The marker at the start of an item's text: GitHub wants whitespace after it.
_MARKER = re.compile(r"\[([ xX])\][ \t]+")

# The same marker on the item's line in the source, after any quote prefixes and
# the bullet or number.
_SOURCE_MARKER = re.compile(
    r"^([ \t]*(?:>[ \t]*)*(?:[-*+]|\d{1,9}[.)])[ \t]+\[)([ xX])(\])"
)

# One box for both states, in plain text glyphs: a terminal font may draw ☐ small
# and ☑ as a coloured emoji. ✓ has no emoji form.
_BOXES = {False: "[ ] ", True: "[✓] "}


def tasks_plugin(md: MarkdownIt) -> None:
    """Mark list items that start with `[ ]` or `[x]` as tasks.

    The item's `list_item_open` token gets `meta["task"]`, True when ticked, and
    the marker is taken off the item's text.
    """

    def mark(state: StateCore) -> None:
        tokens = state.tokens
        for index in range(2, len(tokens)):
            item, paragraph, inline = tokens[index - 2 : index + 1]
            if not (
                item.type == "list_item_open"
                and paragraph.type == "paragraph_open"
                and inline.type == "inline"
                and inline.children
                and inline.children[0].type == "text"
            ):
                continue
            first = inline.children[0]
            marker = _MARKER.match(first.content)
            if marker is None:
                continue
            item.meta["task"] = marker.group(1) != " "
            first.content = first.content[marker.end() :]
            inline.content = inline.content[marker.end() :]

    md.core.ruler.after("inline", "frod_tasks", mark)


def tick(path: Path, source: str, line: int, done: bool) -> str:
    """Set the task on `line` of the file at `path` ticked or not.

    Args:
        path: The document on disk.
        source: The text the document was drawn from, to catch an edit made since.
        line: The task's line, counted from 0.
        done: Tick it (True) or clear it (False).

    Returns:
        The file's new text.

    Raises:
        ValueError: The file has changed since it was drawn, or the line holds no task.
        OSError: The file could not be read or written.
    """
    # newline="" keeps the file's own line endings when it is written back.
    with path.open(encoding="utf-8", newline="") as file:
        text = file.read()
    if text.splitlines() != source.splitlines():
        raise ValueError("The file has changed since it was opened: reload it with Ctrl+R.")
    lines = text.splitlines(keepends=True)
    new, count = _SOURCE_MARKER.subn(
        lambda match: f"{match[1]}{'x' if done else ' '}{match[3]}", lines[line], count=1
    )
    if not count:
        raise ValueError(f"Line {line + 1} has no task on it.")
    lines[line] = new
    text = "".join(lines)
    with path.open("w", encoding="utf-8", newline="") as file:
        file.write(text)
    return text


class TaskBox(MarkdownBullet):
    """A task's box, in the bullet's place: click it to tick or clear the task."""

    DEFAULT_CSS = """
    /* One line high, so the hover shows on the box alone and not beside nested items. */
    TaskBox {
        height: 1;
    }

    TaskBox:hover {
        color: $text;
    }
    """

    def __init__(self, line: int, done: bool) -> None:
        super().__init__()
        self.line = line
        """The task's line in the source, counted from 0."""
        self.done = done
        """Is the task ticked?"""
        self.symbol = _BOXES[done]

    def on_click(self, event: Click) -> None:
        event.stop()
        markdown = self.query_ancestor(Markdown)
        path: Path | None = getattr(markdown, "path", None)
        if path is None:
            self.notify("Only a document on disk can have its tasks ticked.", severity="warning")
            return
        try:
            text = tick(path, markdown.source, self.line, not self.done)
        except (OSError, ValueError) as error:
            self.notify(str(error), title="Task not changed", severity="error")
            return
        # Textual keeps the source privately; it has to match the file for the next tick.
        markdown._markdown = text
        self.done = not self.done
        self.symbol = _BOXES[self.done]


def _task_box(item: MarkdownBlock) -> TaskBox | None:
    """The box for a list item the plugin marked as a task, or None for any other."""
    done = item._token.meta.get("task")
    if done is None or item._token.map is None:
        return None
    return TaskBox(item._token.map[0], done)


class MarkdownBulletList(TextualMarkdownBulletList):
    """A bullet list whose task items have a box to tick in place of the bullet."""

    def compose(self) -> ComposeResult:
        # Textual's own compose, with a TaskBox for items the plugin marked.
        for block in self._blocks:
            if isinstance(block, MarkdownListItem):
                bullet = _task_box(block)
                if bullet is None:
                    bullet = MarkdownBullet()
                    bullet.symbol = block.bullet
                yield Horizontal(bullet, Vertical(*block._blocks))
        self._blocks.clear()


class MarkdownOrderedList(TextualMarkdownOrderedList):
    """A numbered list whose task items have a box to tick after the number."""

    def compose(self) -> ComposeResult:
        # Textual's own compose, with a TaskBox after the number of a marked item.
        suffix = ". "
        start = 1
        if self._blocks and isinstance(self._blocks[0], MarkdownListItem):
            try:
                start = int(self._blocks[0].bullet)
            except ValueError:
                pass
        width = max(
            (len(f"{number}{suffix}") for number, _ in enumerate(self._blocks, start)),
            default=0,
        )
        for number, block in enumerate(self._blocks, start):
            if isinstance(block, MarkdownListItem):
                bullet = MarkdownBullet()
                bullet.symbol = f"{number}{suffix}".rjust(width + 1)
                box = _task_box(block)
                yield Horizontal(bullet, *([box] if box else []), Vertical(*block._blocks))
        self._blocks.clear()
