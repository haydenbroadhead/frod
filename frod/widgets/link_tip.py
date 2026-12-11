"""The tooltip that says where the link under the mouse goes.

Textual's own tooltip hides on every mouse move and comes back only after the
next, which makes a no-delay tooltip blink and can leave it hidden when the mouse
stops. This one is shown and hidden by the viewer directly, follows the mouse
along the link, and waits `link_tooltip_delay` seconds (from the config) first.
"""

from __future__ import annotations

from textual.timer import Timer
from textual.widgets import Static

from ..data import load_config


class LinkTip(Static):
    """A tooltip for links: shown and hidden on request, never by itself."""

    DEFAULT_CSS = """
    LinkTip {
        overlay: screen;
        constrain: inside inflect;
        display: none;
        width: auto;
        height: auto;
        max-width: 60;
        margin: 1 0;
        padding: 0 1;
        offset-x: -50%;
        background: $panel;
        border: solid $accent;
    }
    """

    def __init__(self) -> None:
        super().__init__(markup=False)
        self._pending: Timer | None = None

    def show(self, text: str) -> None:
        """Show `text` at the mouse, at once if already showing, else after the configured delay."""
        self.update(text)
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
