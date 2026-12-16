"""The markdown viewer itself."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Callable
from webbrowser import open as open_url

from httpx import URL, AsyncClient, HTTPStatusError, RequestError
from markdown_it import MarkdownIt
from mdit_py_plugins import front_matter
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.events import Leave, MouseMove
from textual.message import Message
from textual.reactive import var
from typing_extensions import Final

from .. import __version__
from ..dialogs import ErrorDialog
from ..find import Finder
from ..utility.advertising import APPLICATION_TITLE, FORKED_FROM, USER_AGENT
from ..links import describe, href_at, resolve
from ..look import Markdown
from ..tasks import tasks_plugin
from .link_tip import LinkTip

WELCOME = f"""\
# {APPLICATION_TITLE} {__version__}

Welcome to {APPLICATION_TITLE}, {FORKED_FROM}!
"""


class History:
    """Holds the browsing history for the viewer."""

    MAXIMUM_HISTORY_LENGTH: Final[int] = 256
    """The maximum number of items we'll keep in history."""

    def __init__(self, history: list[Path | URL] | None = None) -> None:
        """Initialise the history object."""
        self._history: deque[Path | URL] = deque(
            history or [], maxlen=self.MAXIMUM_HISTORY_LENGTH
        )
        """The list that holds the history of locations visited."""
        self._current: int = max(len(self._history) - 1, 0)
        """The current location."""
        self._floor: int = len(self._history)
        """The first location of this session: Back never goes below it.

        The saved history is the History pane's list, not a trail to walk back
        through, so everything loaded at startup sits below the floor.
        """

    def resume(self) -> None:
        """Start this session on the last saved location, re-shown at startup."""
        self._floor = max(len(self._history) - 1, 0)

    @property
    def location(self) -> Path | URL | None:
        """The current location in the history."""
        try:
            return self._history[self._current]
        except IndexError:
            return None

    @property
    def current(self) -> int | None:
        """The current location in history, or None if there is no current location."""
        return None if self.location is None else self._current

    @property
    def locations(self) -> list[Path | URL]:
        """The locations in the history."""
        return list(self._history)

    def remember(self, location: Path | URL) -> None:
        """Remember a new location in the history.

        Args:
            location: The location to remember.
        """
        if len(self._history) == self._history.maxlen:
            # The append drops the oldest entry, shifting every index down.
            self._floor = max(self._floor - 1, 0)
        self._history.append(location)
        self._current = len(self._history) - 1

    @property
    def can_go_back(self) -> bool:
        """Is there an earlier location to go back to?"""
        return self._current > self._floor

    @property
    def can_go_forward(self) -> bool:
        """Is there a later location to go forward to?"""
        return self._current < len(self._history) - 1

    def back(self) -> bool:
        """Go back in the history.

        Returns:
            `True` if the location changed, `False` if not.
        """
        if self.can_go_back:
            self._current -= 1
            return True
        return False

    def forward(self) -> bool:
        """Go forward in the history.

        Returns:
            `True` if the location changed, `False` if not.
        """
        if self.can_go_forward:
            self._current += 1
            return True
        return False

    def __delitem__(self, index: int) -> None:
        del self._history[index]
        if index < self._floor:
            self._floor -= 1
        self._current = max(len(self._history) - 1, self._current)


class Viewer(VerticalScroll, can_focus=True, can_focus_children=True):
    """The markdown viewer class."""

    DEFAULT_CSS = """
    Viewer {
        width: 1fr;
        scrollbar-gutter: stable;
    }
    """

    BINDINGS = [
        Binding("w,k", "scroll_up", "", show=False),
        Binding("s,j", "scroll_down", "", show=False),
        Binding("space", "page_down", "", show=False),
        Binding("b", "page_up", "", show=False),
    ]
    """Bindings for the Markdown viewer widget."""

    history: var[History] = var(History)
    """The browsing history."""

    viewing_location: var[bool] = var(False)
    """Is an actual location being viewed?"""

    class ViewerMessage(Message):
        """Base class for viewer messages."""

        def __init__(self, viewer: Viewer) -> None:
            """Initialise the message.

            Args:
                viewer: The viewer sending the message.
            """
            super().__init__()
            self.viewer: Viewer = viewer
            """The viewer that sent the message."""

    class LocationChanged(ViewerMessage):
        """Message sent when the viewer location changes."""

    class HistoryUpdated(ViewerMessage):
        """Message sent when the history is updated."""

    class Found(ViewerMessage):
        """Message sent when what find has found changes."""

        def __init__(self, viewer: Viewer, current: int | None, total: int) -> None:
            super().__init__(viewer)
            self.current = current
            """The match being looked at, counted from 0; None with no matches."""
            self.total = total
            """How many matches there are."""

    WATCH_SECONDS: Final[float] = 1.0
    """How often the document on disk is checked for changes."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._finder = Finder()
        self._find_text = ""
        """What find in page is looking for; empty when it isn't."""
        self._on_disk: tuple[Path, int] | None = None
        """The file being shown and its modification time when last read."""

    def on_mount(self) -> None:
        """Start watching the document on disk."""
        self.set_interval(self.WATCH_SECONDS, self._check_disk)

    def compose(self) -> ComposeResult:
        """Compose the markdown viewer."""
        # Empty until there's something to show: a file opened at startup would
        # otherwise flash the welcome text up first.
        yield Markdown(
            "",
            parser_factory=lambda: MarkdownIt("gfm-like")
            .use(front_matter.front_matter_plugin)
            .use(tasks_plugin),
        )

    @property
    def document(self) -> Markdown:
        """The markdown document."""
        return self.query_one(Markdown)

    @property
    def location(self) -> Path | URL | None:
        """The location that is currently being visited."""
        return self.history.location if self.viewing_location else None

    def on_mouse_move(self, event: MouseMove) -> None:
        """Hovering a link shows where it goes; moving off it hides that."""
        tip = self.screen.query_one(LinkTip)
        href = href_at(event.style)
        if href is None:
            tip.hide()
        else:
            tip.show(describe(resolve(href, self.location), href))

    def on_leave(self, _: Leave) -> None:
        self.screen.query_one(LinkTip).hide()

    # A click (which may load another page) or a scroll moves the text from under
    # the mouse without a mouse move, so the tooltip would be left pointing at nothing.
    on_mouse_down = on_mouse_scroll_up = on_mouse_scroll_down = on_leave

    def scroll_to_block(self, block_id: str) -> None:
        """Scroll the document to the given block ID.

        Args:
            block_id: The ID of the block to scroll to.
        """
        self.scroll_to_widget(self.document.query_one(f"#{block_id}"), top=True)

    def _post_load(self, location: Path | URL, remember: bool = True) -> None:
        """Perform some post-load tasks.

        Args:
            location: The location that has been loaded.
            remember: Should we remember the location in the history?
        """
        # We've loaded something fresh, ensure we're at the top.
        self.scroll_home(animate=False)
        self._watch(location)
        self.call_after_refresh(self._refind)
        # If we've made it in here we are viewing an actual location.
        self.viewing_location = True
        # Remember the location in the history if we're supposed to.
        if remember:
            self.history.remember(location)
            self.post_message(self.HistoryUpdated(self))
        # Let anyone else know we've changed location.
        self.post_message(self.LocationChanged(self))

    @work(exclusive=True)
    async def _local_load(self, location: Path, remember: bool = True) -> None:
        """Load a Markdown document from a local file.

        Args:
            location: The location to load from.
            remember: Should we remember the location in th ehistory?
        """
        try:
            await self.document.load(location)
        except OSError as error:
            self.app.push_screen(
                ErrorDialog(
                    "Error loading local document",
                    f"{location}\n\n{error}.",
                )
            )
        else:
            self._post_load(location, remember)

    @work(exclusive=True)
    async def _remote_load(self, location: URL, remember: bool = True) -> None:
        """Load a Markdown document from a URL.

        Args:
            location: The location to load from.
            remember: Should we remember the location in the history?
        """

        try:
            async with AsyncClient() as client:
                response = await client.get(
                    location,
                    follow_redirects=True,
                    headers={"user-agent": USER_AGENT},
                )
        except RequestError as error:
            self.app.push_screen(ErrorDialog("Error getting document", str(error)))
            return

        try:
            response.raise_for_status()
        except HTTPStatusError as error:
            self.app.push_screen(ErrorDialog("Error getting document", str(error)))
            return

        # There didn't seem to be an error transporting the data, and
        # neither did there seem to be an error with the resource itself. So
        # at this point we should hopefully have the document's content.
        # However... it's possible we've been fooled into loading up
        # something that looked like it was a markdown file, but really it's
        # a web-rendering of such a file; so as a final check we make sure
        # we're looking at something that's plain text, or actually
        # Markdown.
        content_type = response.headers.get("content-type", "")
        if any(
            content_type.startswith(f"text/{sub_type}")
            for sub_type in ("plain", "markdown", "x-markdown")
        ):
            self.document.update(response.text)
            self._post_load(location, remember)
        else:
            # Didn't look like something we could handle with the Markdown
            # viewer. We could throw up an error, or we could just be nice
            # to the user. Let's be nice...
            open_url(str(location))

    def visit(self, location: Path | URL, remember: bool = True) -> None:
        """Visit a location.

        Args:
            location: The location to visit.
            remember: Should this visit be added to the history?
        """
        # Based on the type of the location, load up the content.
        if isinstance(location, Path):
            self._local_load(location.expanduser().resolve(), remember)
        elif isinstance(location, URL):
            self._remote_load(location, remember)
        else:
            raise ValueError("Unknown location type passed to the Markdown viewer")

    def reload(self) -> None:
        """Reload the current location."""
        if self.location is not None:
            self.visit(self.location, False)

    def show(self, content: str) -> None:
        """Show some direct text in the viewer.

        Args:
            content: The text to show.
        """
        self.viewing_location = False
        self._on_disk = None
        self.document.update(content)
        self.scroll_home(animate=False)
        self.call_after_refresh(self._refind)

    def _watch(self, location: Path | URL) -> None:
        """Note the file just loaded, if it came from disk, to notice it changing."""
        self._on_disk = None
        if isinstance(location, Path) and (path := self.document.path) is not None:
            try:
                self._on_disk = (path, path.stat().st_mtime_ns)
            except OSError:
                pass

    def _check_disk(self) -> None:
        """Redraw the document if its file has changed, staying where the reader is."""
        if self._on_disk is None or not self.viewing_location:
            return
        path, seen = self._on_disk
        try:
            changed = path.stat().st_mtime_ns
            if changed == seen:
                return
            self._on_disk = (path, changed)
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return  # Mid-save, or gone: try again on the next tick.
        # Ticking a task writes the file and updates the source to match: nothing to redraw.
        if text.splitlines() != self.document.source.splitlines():
            self._reload_from_disk(path)

    @work(exclusive=True)
    async def _reload_from_disk(self, path: Path) -> None:
        """Redraw the document from its file, keeping the scroll position."""
        y = self.scroll_y
        try:
            await self.document.load(path)
        except OSError:
            return
        self.call_after_refresh(self.scroll_to, y=y, animate=False)
        self.call_after_refresh(self._refind, False)

    def find(self, text: str) -> None:
        """Highlight every match for `text` and show the first; empty text stops finding."""
        self._find_text = text
        self._refind()

    def find_step(self, by: int) -> None:
        """Show the next (1) or previous (-1) match."""
        self._finder.step(by)
        self._found(scroll=True)

    def _refind(self, scroll: bool = True) -> None:
        """Search the document as it is now for the current text."""
        self._finder.search(self.document, self._find_text)
        self._found(scroll)

    def _found(self, scroll: bool) -> None:
        """Report the matches, and bring the current one into view."""
        match = self._finder.current
        self.post_message(self.Found(self, self._finder.index if match else None, len(self._finder.matches)))
        if match is None or not scroll:
            return
        self.scroll_to_widget(match.block, top=True, animate=False)
        line = match.line
        if line:
            # A tall block (a long code listing): centre the match's own line.
            self.call_after_refresh(
                lambda: self.scroll_to(
                    y=self.scroll_y + match.block.region.y - self.content_region.y
                    + line - self.content_region.height // 2,
                    animate=False,
                )
            )

    def _jump(self, direction: Callable[[], bool]) -> None:
        """Jump in a particular direction within the history.

        Args:
            direction: A function that jumps in the desired direction.
        """
        if direction():
            if self.history.location is not None:
                self.visit(self.history.location, remember=False)

    def back(self) -> None:
        """Go back in the viewer history."""
        self._jump(self.history.back)

    def forward(self) -> None:
        """Go forward in the viewer history."""
        self._jump(self.history.forward)

    def load_history(self, history: list[Path | URL]) -> None:
        """Load up a history list from the given history.

        Args:
            history: The history load up from.
        """
        self.history = History(history)
        self.post_message(self.HistoryUpdated(self))

    def delete_history(self, history_id: int) -> None:
        """Delete an item from the history.

        Args:
            history_id: The ID of the history item to delete.
        """
        try:
            del self.history[history_id]
        except IndexError:
            pass
        else:
            self.post_message(self.HistoryUpdated(self))

    def clear_history(self) -> None:
        """Clear down the whole of history."""
        self.load_history([])
