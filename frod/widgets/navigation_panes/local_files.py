"""Provides the local files navigation pane."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from httpx import URL
from textual.app import ComposeResult
from textual.message import Message
from textual.widgets import DirectoryTree

from ...utility import is_likely_url, maybe_markdown
from .navigation_pane import NavigationPane


def starting_folder(initial_location: str | None) -> Path:
    """The folder the Local tab starts in, for what Frod was launched with.

    Args:
        initial_location: The location given on the command line, if any.

    Returns:
        The top of the git repository holding the opened file, else the
        file's own folder. With no local file (nothing, or a URL) the same
        is asked of the folder Frod was launched from. Home if all else fails.
    """
    home = Path("~").expanduser()
    try:
        start = Path.cwd()
    except OSError:  # Launched from a folder that has since been deleted.
        start = home
    if initial_location and not is_likely_url(initial_location):
        given = Path(initial_location).expanduser().resolve()
        if given.is_dir():
            start = given
        elif given.is_file():
            start = given.parent
    if not start.is_dir():
        return home
    return next((folder for folder in (start, *start.parents) if (folder / ".git").exists()), start)


class FilteredDirectoryTree(DirectoryTree):  # pylint:disable=too-many-ancestors
    """A `DirectoryTree` filtered for the markdown viewer."""

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        """Filter the directory tree for the Markdown viewer.

        Args:
            paths: The paths to be filtered.

        Returns:
            The parts filtered for the Markdown viewer.

        The filtered set will include all filesystem entries that aren't
        hidden (in a Unix sense of hidden) which are either a directory or a
        file that looks like it could be a Markdown document.
        """
        try:
            return [
                path
                for path in paths
                if not path.name.startswith(".")
                and path.is_dir()
                or (path.is_file() and maybe_markdown(path))
            ]
        except PermissionError:
            return []


class LocalFiles(NavigationPane):
    """Local file picking navigation pane."""

    DEFAULT_CSS = """
    LocalFiles {
        height: 100%;
    }

    LocalFiles > DirectoryTree {
        background: $panel;
        width: 1fr;
    }

    LocalFiles > DirectoryTree:focus .tree--cursor, LocalFiles > DirectoryTree .tree--cursor {
        background: $accent 50%;
        color: $text;
    }
    """

    def __init__(self, root: Path) -> None:
        """Initialise the local files navigation pane.

        Args:
            root: The folder to show first.
        """
        super().__init__("Local")
        self._root = root

    def compose(self) -> ComposeResult:
        """Compose the child widgets."""
        yield FilteredDirectoryTree(self._root)

    def chdir(self, path: Path) -> None:
        """Change the filesystem view to the given directory.

        Args:
            path: The path to change to.
        """
        self.query_one(FilteredDirectoryTree).path = path

    def set_focus_within(self) -> None:
        """Focus the directory tree.."""
        self.query_one(DirectoryTree).focus(scroll_visible=False)

    class Goto(Message):
        """Message that requests the viewer goes to a given location."""

        def __init__(self, location: Path | URL) -> None:
            """Initialise the history goto message.

            Args:
                location: The location to go to.
            """
            super().__init__()
            self.location = location
            """The location to go to."""

    def on_directory_tree_file_selected(
        self, event: DirectoryTree.FileSelected
    ) -> None:
        """Handle a file being selected in the directory tree.

        Args:
            event: The direct tree selection event.
        """
        event.stop()
        self.post_message(self.Goto(Path(event.path)))
