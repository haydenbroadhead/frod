"""The footer: each action as `Name (key)`, divided by heavy rules.

Textual's footer draws the key first, in a block of its own colour, then the
description. Frod's leads with the action and puts the key in brackets after it,
with a heavy rule (`┃`) between one action and the next.
"""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.widgets import Footer as TextualFooter
from textual.widgets._footer import FooterKey


class ActionKey(FooterKey):
    """One footer entry: the action's name, then its key in brackets."""

    DEFAULT_CSS = """
    ActionKey {
        padding: 0 1;
        border-left: heavy $foreground 60%;

        &:first-of-type {
            border-left: none;
        }
    }
    """

    def render(self) -> Text:
        key = Text(f"({self.key_display})", self.get_component_rich_style("footer-key--key"))
        if not self.description:
            return key
        label = Text.assemble(
            (self.description, self.get_component_rich_style("footer-key--description")),
            " ",
            key,
        )
        label.stylize_before(self.rich_style)
        return label


class Footer(TextualFooter):
    """Textual's footer, with each of its keys drawn as an ActionKey."""

    def compose(self) -> ComposeResult:
        for widget in super().compose():
            if type(widget) is not FooterKey:
                yield widget
                continue
            yield ActionKey(
                widget.key,
                widget.key_display,
                widget.description,
                widget.action,
                disabled=widget._disabled,
                tooltip=str(widget.tooltip or ""),
                classes=" ".join(widget.classes - {"-disabled"}),
            ).data_bind(compact=TextualFooter.compact)
