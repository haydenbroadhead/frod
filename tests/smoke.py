"""Headless smoke test: drive Frod's main features on the installed Textual.

Run with `python tests/smoke.py`. XDG dirs are pointed at a temp dir so it never
touches real bookmarks, history or config. Exits non-zero on the first failure.
"""

import asyncio
import os
import sys
import tempfile
from argparse import Namespace
from pathlib import Path

os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()

from frod.app.app import MarkdownViewer  # noqa: E402  (after the XDG override)

README = Path(__file__).resolve().parent.parent / "README.md"
FAILED = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}{' -- ' + detail if detail else ''}")
    if not ok:
        FAILED.append(name)


async def main() -> None:
    app = MarkdownViewer(cli_args=Namespace(file=[str(README)]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        check("opens a file", type(app.screen).__name__ == "Main", type(app.screen).__name__)

        # Each navigation pane and dialog must open and close without an exception.
        for key in ["ctrl+n", "ctrl+t", "ctrl+b", "ctrl+y", "ctrl+l", "ctrl+n",
                    "f1", "escape", "f2", "escape", "f3", "escape"]:
            await pilot.press(key)
            await pilot.pause(0.3)
        check("panes and dialogs", type(app.screen).__name__ == "Main", type(app.screen).__name__)

        # Mouse drag selection over the document is the reason for the Textual upgrade.
        await pilot.mouse_down(offset=(40, 8))
        await pilot.hover(offset=(90, 14))
        await pilot.mouse_up(offset=(90, 14))
        await pilot.pause(0.3)
        selected = app.screen.get_selected_text() or ""
        check("drag selects text", bool(selected.strip()), repr(selected[:60]))

        # The Frogmouth look: old palette, boxed headings, green filled bullets.
        check("frogmouth theme", app.theme == "frogmouth-dark", app.theme)
        h1 = app.screen.query("MarkdownH1").first()
        check("boxed H1", h1.styles.background.hex == "#0053AA", h1.styles.background.hex)
        bullet = app.screen.query("MarkdownBulletList MarkdownBullet").first()
        check("filled bullet", str(bullet.symbol).startswith("\u25cf"), repr(bullet.symbol))
        await pilot.press("f10")
        await pilot.pause(0.3)
        check("f10 to light", app.theme == "frogmouth-light", app.theme)
        await pilot.press("f10")
        await pilot.pause(0.3)

        # Omnibox: open a file by path and quit-free commands.
        await pilot.press("ctrl+u")
        for ch in "about":
            await pilot.press(ch)
        await pilot.press("enter")
        await pilot.pause(0.3)
        await pilot.press("escape")
        check("omnibox command", type(app.screen).__name__ == "Main", type(app.screen).__name__)

    check("no crash on exit", app.return_code in (0, None), str(app.return_code))


asyncio.run(main())
sys.exit(1 if FAILED else 0)
