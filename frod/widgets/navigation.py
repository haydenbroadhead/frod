"""Provides the navigation panel widget."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual import events
from textual.containers import Vertical
from textual.message import Message
from textual.reactive import var
from textual.widget import Widget
from textual.widgets import TabbedContent, Tabs
from typing_extensions import Self

from ..data import load_config, save_config
from .navigation_panes.bookmarks import Bookmarks
from .navigation_panes.history import History
from .navigation_panes.local_files import LocalFiles
from .navigation_panes.navigation_pane import NavigationPane
from .navigation_panes.table_of_contents import TableOfContents


class NavigationEdge(Widget):
    """The navigation panel's inner edge: drag it to make the panel wider or narrower."""

    DEFAULT_CSS = """
    NavigationEdge {
        dock: right;
        width: 1;
        height: 100%;
        background: $panel;
        pointer: ew-resize;
    }

    NavigationEdge:hover, NavigationEdge.-dragging {
        background: $accent;
    }
    """

    ALLOW_SELECT = False

    MIN_WIDTH = 20
    """The narrowest the panel can be dragged."""

    MIN_VIEWER = 20
    """The narrowest the document beside it can be left."""

    def render(self) -> str:
        """Draw nothing: a bare Widget would print its own class name."""
        return ""

    def on_mouse_down(self, event: events.MouseDown) -> None:
        """Start dragging."""
        event.stop()
        self.capture_mouse()
        self.add_class("-dragging")

    def on_mouse_move(self, event: events.MouseMove) -> None:
        """Follow the pointer with the panel's edge."""
        if not self.has_class("-dragging") or (panel := self.parent) is None:
            return
        panel.styles.width = self.clamp(event.screen_x - panel.region.x + 1)

    def clamp(self, width: int) -> int:
        """Keep a panel width between the narrowest allowed and what leaves the document room."""
        widest = max(self.MIN_WIDTH, self.screen.size.width - self.MIN_VIEWER)
        return min(max(width, self.MIN_WIDTH), widest)

    def on_mouse_up(self, event: events.MouseUp) -> None:
        """Stop dragging and remember the width."""
        if not self.has_class("-dragging") or (panel := self.parent) is None:
            return
        event.stop()
        self.release_mouse()
        self.remove_class("-dragging")
        config = load_config()
        config.navigation_width = panel.outer_size.width
        save_config(config)


class Navigation(Vertical, can_focus=False, can_focus_children=True):
    """A navigation panel widget."""

    DEFAULT_CSS = """
    Navigation {
        width: 44;
        background: $panel;
        display: block;
        dock: left;
    }

    Navigation.hidden {
        display: none;
    }

    TabbedContent {
        height: 100% !important;
    }

    ContentSwitcher {
        height: 1fr !important;
    }
    """

    BINDINGS = [
        # Not ctrl+left/right: those are Back and Forward everywhere.
        Binding("comma,a,shift+left,h", "previous_tab", "", show=False),
        Binding("full_stop,d,shift+right,l", "next_tab", "", show=False),
    ]
    """Bindings local to the navigation pane."""

    popped_out: var[bool] = var(False)
    """Is the navigation popped out?"""

    def __init__(self, local_root: Path) -> None:
        """Initialise the navigation panel.

        Args:
            local_root: The folder the Local tab shows first.
        """
        super().__init__()
        self._local_root = local_root

    def compose(self) -> ComposeResult:
        """Compose the content of the navigation pane."""
        self.popped_out = False
        # pylint:disable=attribute-defined-outside-init
        self._contents = TableOfContents()
        self._local_files = LocalFiles(self._local_root)
        self._bookmarks = Bookmarks()
        self._history = History()
        yield NavigationEdge()
        with TabbedContent() as tabs:
            self._tabs = tabs
            yield self._contents
            yield self._local_files
            yield self._bookmarks
            yield self._history

    def on_mount(self) -> None:
        """Configure navigation once the DOM is set up."""
        # A width saved on a wider terminal (or edited by hand) must still leave the document room.
        self.styles.width = self.query_one(NavigationEdge).clamp(load_config().navigation_width)

    class Hidden(Message):
        """Message sent when the navigation is hidden."""

    def watch_popped_out(self) -> None:
        """Watch for changes to the popped out state."""
        self.set_class(not self.popped_out, "hidden")
        if not self.popped_out:
            self.post_message(self.Hidden())

    def toggle(self) -> None:
        """Toggle the popped/unpopped state."""
        self.popped_out = not self.popped_out

    @property
    def table_of_contents(self) -> TableOfContents:
        """The table of contents widget."""
        return self._contents

    @property
    def local_files(self) -> LocalFiles:
        """The local files widget."""
        return self._local_files

    @property
    def bookmarks(self) -> Bookmarks:
        """The bookmarks widget."""
        return self._bookmarks

    @property
    def history(self) -> History:
        """The history widget."""
        return self._history

    def jump_to_local_files(self, target: Path | None = None) -> Self:
        """Switch to and focus the local files pane.

        Returns:
            Self.
        """
        if (
            self.popped_out
            and target is None
            and self.query_one(Tabs).active == self._local_files.id
        ):
            self.popped_out = False
        else:
            self.popped_out = True
            if target is not None:
                self._local_files.chdir(target)
            self._local_files.activate().set_focus_within()
        return self

    def jump_to_bookmarks(self) -> Self:
        """Switch to and focus the bookmarks pane.

        Returns:
            Self.
        """
        if self.popped_out and self.query_one(Tabs).active == self._bookmarks.id:
            self.popped_out = False
        else:
            self.popped_out = True
            self._bookmarks.activate().set_focus_within()
        return self

    def jump_to_history(self) -> Self:
        """Switch to and focus the history pane.

        Returns:
            Self.
        """
        if self.popped_out and self.query_one(Tabs).active == self._history.id:
            self.popped_out = False
        else:
            self.popped_out = True
            self._history.activate().set_focus_within()
        return self

    def jump_to_contents(self) -> Self:
        """Switch to and focus the table of contents pane.

        Returns:
            Self.
        """
        if self.popped_out and self.query_one(Tabs).active == self._contents.id:
            self.popped_out = False
        else:
            self.popped_out = True
            self._contents.activate().set_focus_within()
        return self

    def action_previous_tab(self) -> None:
        """Switch to the previous tab in the navigation pane."""
        self.query_one(Tabs).action_previous_tab()
        self.focus_tab()

    def action_next_tab(self) -> None:
        """Switch to the next tab in the navigation pane."""
        self.query_one(Tabs).action_next_tab()
        self.focus_tab()

    def focus_tab(self) -> None:
        """Focus the currently active tab."""
        if active := self.query_one(Tabs).active:
            self.query_one(
                f"NavigationPane#{active}", NavigationPane
            ).set_focus_within()
