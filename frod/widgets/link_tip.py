"""The tooltip that says where the link under the mouse goes.

Textual's own tooltip hides on every mouse move and comes back only after the
next, which makes a no-delay tooltip blink and can leave it hidden when the mouse
stops. This one is shown and hidden by the viewer directly, follows the mouse
along the link, and waits `link_tooltip_delay` seconds (from the config) first.

It draws its own frame, with one-eighth lines on the outermost edge of its coloured
box (`▔ ▁ ▏ ▕`) and the one-eighth corner blocks (`🭽 🭾 🭼 🭿`) joining them. A cell is
about twice as tall as it is wide, so the sides come out about half as thick as the
top and bottom; every other way of drawing it in text cells was worse. Quarter-width
sides match the thickness but step down at the corners, and lines drawn in the rows
outside the box blank the document text across the tooltip's width.

Textual's own borders can't do this: `solid` runs its lines through the middle of
the outer cells, and hkey/vkey fill the corners with the top and bottom lines,
leaving the sides short of them.
"""

from __future__ import annotations

from rich.cells import cell_len
from rich.text import Text
from textual.timer import Timer
from textual.widget import Widget

from ..data import load_config


class LinkTip(Widget):
    """A tooltip for links: shown and hidden on request, never by itself."""

    DEFAULT_CSS = """
    LinkTip {
        overlay: screen;
        constrain: inside inflect;
        display: none;
        width: auto;
        height: auto;
        margin: 1 0;
        offset-x: -50%;
        background: $panel;

        & > .link-tip--frame {
            color: $accent;
        }
    }
    """

    COMPONENT_CLASSES = {"link-tip--frame"}

    def __init__(self) -> None:
        super().__init__()
        self._text = ""
        self._pending: Timer | None = None

    def render(self) -> Text:
        # Cut a long target to fit the screen, frame and a space either side included.
        room = max(self.screen.size.width - 4, 1)
        text = Text(self._text, no_wrap=True)
        if cell_len(self._text) > room:
            text.truncate(room, overflow="ellipsis")
        width = text.cell_len
        frame = self.get_component_rich_style("link-tip--frame")
        return Text("\n").join(
            [
                Text("🭽" + "▔" * (width + 2) + "🭾", frame),
                Text.assemble(("▏", frame), " ", text, " ", ("▕", frame)),
                Text("🭼" + "▁" * (width + 2) + "🭿", frame),
            ]
        )

    def show(self, text: str) -> None:
        """Show `text` at the mouse, at once if already showing, else after the configured delay."""
        if text != self._text:
            self._text = text
            self.refresh(layout=True)
        if self.display:
            self.absolute_offset = self.app.mouse_position
            return
        if self._pending is not None:
            return
        delay = load_config().link_tooltip_delay
        if delay <= 0:
            self._appear()
        else:
            self._pending = self.set_timer(delay, self._appear)

    def hide(self) -> None:
        """Hide the tooltip and drop any pending show."""
        if self._pending is not None:
            self._pending.stop()
            self._pending = None
        self.display = False

    def on_mouse_move(self) -> None:
        # Sitting a line below the mouse, the tooltip is in the way of a move down
        # the page. Getting out of the way lets the next move reach the text under it.
        self.hide()

    def _appear(self) -> None:
        self._pending = None
        self.absolute_offset = self.app.mouse_position
        self.display = True
