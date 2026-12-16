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
                    "f1", "escape", "f3", "escape"]:
            await pilot.press(key)
            await pilot.pause(0.3)
        check("panes and dialogs", type(app.screen).__name__ == "Main", type(app.screen).__name__)

        # Mouse drag selection over the document is the reason for the Textual upgrade.
        # Drag across the first paragraph of text, wherever the logo pushes it.
        text = next(p for p in app.screen.query("MarkdownParagraph") if p._content.plain.strip())
        start, end = (text.region.x + 2, text.region.y), (text.region.right - 2, text.region.y)
        await pilot.mouse_down(offset=start)
        await pilot.hover(offset=end)
        await pilot.mouse_up(offset=end)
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


async def links() -> None:
    """A link to another local Markdown file opens it in Frod, not in a browser."""
    docs = Path(tempfile.mkdtemp())
    (docs / "first.md").write_text("# First\n\nSee [the second](second.md).\n")
    (docs / "second.md").write_text("# Second\n")
    app = MarkdownViewer(cli_args=Namespace(file=[str(docs / "first.md")]))
    opened: list[str] = []
    app.open_url = lambda url, **_: opened.append(url)  # type: ignore[method-assign]
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        markdown = app.screen.query_one("Viewer Markdown")
        markdown.post_message(markdown.LinkClicked(markdown, "second.md"))
        await pilot.pause(1)
        location = app.screen.query_one("Viewer").location
        check("local link opens in frod", location == docs / "second.md", str(location))
        check("local link not sent to browser", not opened, repr(opened))

        # Back and Forward in the footer: clickable, and disabled at either end.
        def footer_key(action: str):
            return next(k for k in app.screen.query("FooterKey") if k.action == action)

        labels = [k.render().plain for k in app.screen.query("FooterKey")]
        check("footer reads action (key)", labels[:3] == ["Back (CTRL+←)", "Forward (CTRL+→)", "Help (F1)"],
              repr(labels))
        keys = list(app.screen.query("FooterKey"))
        check("footer keys divided", not keys[0].styles.border_left[0] and all(k.styles.border_left[0] for k in keys[1:]))
        check("back enabled", not footer_key("backward").has_class("-disabled"))
        check("forward disabled at the end", footer_key("forward").has_class("-disabled"))
        await pilot.click(footer_key("backward"))
        await pilot.pause(1)
        viewer = app.screen.query_one("Viewer")
        check("back click goes back", viewer.location == docs / "first.md", str(viewer.location))
        check("forward enabled after back", not footer_key("forward").has_class("-disabled"))
        await pilot.click(footer_key("forward"))
        await pilot.pause(1)
        check("forward click goes forward", viewer.location == docs / "second.md", str(viewer.location))


async def link_tooltips() -> None:
    """Hovering a link shows an icon for its kind and its target, at once or after the configured delay."""
    from frod.data import load_config, save_config

    docs = Path(tempfile.mkdtemp())
    (docs / "first.md").write_text(
        "# First\n\n[local](sub/../second.md)\n\n[web](https://example.com/)\n\n"
        "[section](#first)\n\n[gone](missing.md)\n\nplain text\n"
    )
    (docs / "second.md").write_text("# Second\n")
    (docs / "sub").mkdir()
    app = MarkdownViewer(cli_args=Namespace(file=[str(docs / "first.md")]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        paragraphs = list(app.screen.query("Viewer MarkdownParagraph"))
        tip = app.screen.query_one("LinkTip")

        async def tip_over(index: int, x: int = 1) -> str | None:
            # The tooltip under the line above can be in the way; the first move clears it.
            for step in (x + 1, x):
                await pilot.hover(paragraphs[index], offset=(step, 0))
                await pilot.pause(0.05)
            return str(tip.render().split()[1])[2:-2] if tip.display else None

        local = await tip_over(0)
        check("hover: local markdown", local == f"📄 {docs / 'second.md'}", repr(local))
        check("hover: shown at once", local is not None)
        await pilot.hover(paragraphs[0], offset=(3, 0))
        await pilot.pause(0.05)
        check("hover: still shown moving along the link", tip.display)
        lines = tip.render().split()
        frame = [line.plain for line in lines]
        check("hover: framed on the edge", frame[0][0] + frame[0][-1] + frame[2][0] + frame[2][-1] == "🭽🭾🭼🭿"
              and set(frame[0][1:-1]) == {"▔"} and set(frame[2][1:-1]) == {"▁"}
              and frame[1][0] + frame[1][-1] == "▏▕" and len({line.cell_len for line in lines}) == 1, repr(frame))
        check("hover: one line", tip.region.height == 3, repr(tip.region))
        web = await tip_over(1)
        check("hover: web link", web == "🌐 https://example.com/", repr(web))
        section = await tip_over(2)
        check("hover: section", section == "§ #first", repr(section))
        gone = await tip_over(3)
        check("hover: unfollowable", gone == "⚠ missing.md", repr(gone))
        check("hover: off a link hides it", await tip_over(4) is None)

        config = load_config()
        config.link_tooltip_delay = 0.3
        save_config(config)
        check("hover: waits for the configured delay", await tip_over(1) is None)
        await pilot.pause(0.4)
        check("hover: shown after the delay", tip.display)
        config.link_tooltip_delay = 0.0
        save_config(config)


async def session_history() -> None:
    """Back is per session: it stops at the first page opened, even with saved history."""
    docs = Path(tempfile.mkdtemp())
    for name in ("old", "start", "next"):
        (docs / f"{name}.md").write_text(f"# {name}\n\n[next](next.md)\n")
    from frod.data import save_history
    save_history([docs / "old.md"])
    app = MarkdownViewer(cli_args=Namespace(file=[str(docs / "start.md")]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        viewer = app.screen.query_one("Viewer")
        check("no back on a fresh start", not viewer.history.can_go_back)
        await pilot.press("ctrl+left")
        await pilot.pause(0.5)
        check("back on a fresh start stays", viewer.location == docs / "start.md", str(viewer.location))
        markdown = app.screen.query_one("Viewer Markdown")
        markdown.post_message(markdown.LinkClicked(markdown, "next.md"))
        await pilot.pause(1)
        for _ in range(3):
            await pilot.press("ctrl+left")
            await pilot.pause(0.5)
        check("back stops at the session start", viewer.location == docs / "start.md", str(viewer.location))

    # No file given: Frod reopens the last saved page, and that is the session start.
    app = MarkdownViewer(cli_args=Namespace(file=[]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        viewer = app.screen.query_one("Viewer")
        check("reopened last page", viewer.location == docs / "next.md", str(viewer.location))
        check("no back on a resumed start", not viewer.history.can_go_back)


async def images() -> None:
    """Standalone local images are drawn; everything else stays a clickable placeholder."""
    samples = Path(__file__).resolve().parent.parent / "samples"
    app = MarkdownViewer(cli_args=Namespace(file=[str(samples / "images.md")]))
    async with app.run_test(size=(120, 60)) as pilot:
        await pilot.pause(2)
        drawn = list(app.screen.query("DocumentImage"))
        names = sorted(image.path.name for image in drawn)
        check(
            "standalone and HTML images drawn",
            names == ["gradient.png", "gradient.png", "gradient.png", "triangle copy.png"],
            repr(names),
        )
        html = app.screen.query_one("HtmlImages DocumentImage")
        inner = html.children[0]
        check("HTML width honoured", inner.size.width == 20, f"{inner.size.width} cells for 200px")
        centre_gap = abs((inner.region.x - html.region.x) - (html.region.right - inner.region.right))
        check("HTML align=center honoured", centre_gap <= 1, f"{inner.region} in {html.region}")
        check("images have a size", all(i.size.width and i.size.height for i in drawn),
              repr([tuple(i.size) for i in drawn]))
        text = " ".join(p._content.plain for p in app.screen.query("MarkdownParagraph"))
        for alt in ("the triangle", "Missing picture", "Textual logo"):
            check(f"placeholder kept: {alt}", f"🖼  {alt}" in text, alt)
        drawn[0].scroll_visible(animate=False)
        await pilot.pause(0.3)
        await pilot.click(drawn[0])
        await pilot.pause(0.3)
        check("clicking an image opens nothing", not hasattr(drawn[0], "on_click"))

    # The same image paths mean nothing for a document that isn't on disk.
    app = MarkdownViewer(cli_args=Namespace(file=[]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        markdown = app.screen.query_one("Viewer Markdown")
        await markdown.update((samples / "images.md").read_text())
        await pilot.pause(1)
        check("no images without a directory", not app.screen.query("DocumentImage"))


async def tasks() -> None:
    """Clicking a task's box ticks it in the file; a document not on disk is left alone."""
    docs = Path(tempfile.mkdtemp())
    todo = docs / "todo.md"
    original = "# To do\r\n\r\n- [ ] milk\r\n- [x] eggs\r\n  - [ ] nested\r\n- plain\r\n\r\n1. [ ] numbered\r\n2. not a task\r\n"
    todo.write_bytes(original.encode())
    app = MarkdownViewer(cli_args=Namespace(file=[str(todo)]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        boxes = list(app.screen.query("TaskBox"))
        check("task boxes drawn", [b.symbol for b in boxes] == ["[ ] ", "[✓] ", "[ ] ", "[ ] "],
              repr([b.symbol for b in boxes]))
        text = " ".join(p._content.plain for p in app.screen.query("MarkdownParagraph"))
        check("markers taken off tasks", "[ ] milk" not in text and "milk" in text, text)
        check("numbered marker taken off", "[ ]" not in text and "numbered" in text, text)
        number = boxes[3].parent.children[0]
        check("number before the box", number.symbol.strip() == "1." and number.region.right <= boxes[3].region.x,
              f"{number.symbol!r} {number.region} {boxes[3].region}")
        await pilot.click(boxes[0])
        await pilot.click(boxes[2])
        await pilot.click(boxes[3])
        await pilot.pause(0.3)
        ticked = todo.read_bytes().decode()
        expected = original.replace("- [ ] milk", "- [x] milk").replace("- [ ] nested", "- [x] nested").replace(
            "1. [ ] numbered", "1. [x] numbered")
        check("ticking writes the file", ticked == expected, repr(ticked))
        await pilot.click(boxes[0])
        await pilot.pause(0.3)
        check("clearing writes the file", todo.read_bytes().decode()
              == expected.replace("- [x] milk", "- [ ] milk"), repr(todo.read_bytes()))
        check("box follows the file", boxes[0].symbol == "[ ] " and boxes[2].symbol == "[✓] ")

        # An edit made elsewhere since the page was drawn is never overwritten.
        todo.write_text("- [ ] something else\n")
        await pilot.click(boxes[1])
        await pilot.pause(0.3)
        check("stale page leaves file alone", todo.read_text() == "- [ ] something else\n")

        # Text shown with update() has no file to write to.
        # Through the viewer, as the app does: a bare update() would leave live reload
        # watching the file, and its next check would redraw the page from disk.
        app.screen.query_one("Viewer").show("- [ ] remote task\n")
        await pilot.pause(0.5)
        await pilot.click(app.screen.query_one("TaskBox"))
        await pilot.pause(0.3)
        check("no file, no tick", app.screen.query_one("TaskBox").symbol == "[ ] ")


async def startup() -> None:
    """A file given at startup is the first thing shown; with nothing to open, a welcome."""
    from frod.look import Markdown

    shown: list[str] = []
    update = Markdown.update

    def spy(self, markdown: str):
        shown.append(markdown)
        return update(self, markdown)

    Markdown.update = spy
    try:
        app = MarkdownViewer(cli_args=Namespace(file=[str(README)]))
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(1)
        check("no welcome flash before a file",
              [m[:20] for m in shown if m] == [README.read_text()[:20]], repr([m[:20] for m in shown]))
        shown.clear()
        from frod.data import save_history
        save_history([])
        app = MarkdownViewer(cli_args=Namespace(file=[]))
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause(1)
        check("welcome with nothing to open", any("Welcome to" in m for m in shown), repr(shown))
    finally:
        Markdown.update = update


async def local_root() -> None:
    """The Files tab starts at the git top level, else the file's folder, else the launch folder."""
    from frod.widgets.navigation_panes.local_files import starting_folder

    repo = Path(tempfile.mkdtemp()).resolve()
    (repo / ".git").mkdir()
    (repo / "docs").mkdir()
    (repo / "docs" / "a.md").write_text("# A\n")
    loose = Path(tempfile.mkdtemp()).resolve()
    (loose / "b.md").write_text("# B\n")
    here = os.getcwd()
    try:
        os.chdir(repo / "docs")
        check("root: file in a repo", starting_folder(str(repo / "docs" / "a.md")) == repo)
        check("root: relative file", starting_folder("a.md") == repo)
        check("root: nothing given, launched in a repo", starting_folder(None) == repo)
        check("root: a URL, launched in a repo", starting_folder("https://example.com/x.md") == repo)
        check("root: file outside a repo", starting_folder(str(loose / "b.md")) == loose)
        check("root: missing file falls back to launch folder",
              starting_folder(str(loose / "nope.md")) == repo)
        os.chdir(loose)
        check("root: nothing given, outside a repo", starting_folder(None) == loose)
    finally:
        os.chdir(here)

    app = MarkdownViewer(cli_args=Namespace(file=[str(repo / "docs" / "a.md")]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(0.5)
        tree = app.screen.query_one("FilteredDirectoryTree")
        check("root: Files tab shows it", Path(tree.path) == repo, str(tree.path))
        labels = [str(tab.label) for tab in app.screen.query("Tab")]
        check("files: tab is called Files", "Files" in labels and "Local" not in labels, repr(labels))
        omnibox = app.screen.query_one("Omnibox")
        check("files: commands", all(omnibox._is_command(c) for c in ("files", "f", "local", "l")))


async def navigation() -> None:
    """Back/Forward stay with the panel focused; its edge drags; About is in Help."""
    from frod.data import load_config
    from frod.data.config import config_file

    # An old config still carrying the dock setting must load.
    config_file().write_text('{"navigation_left": false, "navigation_width": 50}')
    load_config.cache_clear()
    check("nav: old config loads", load_config().navigation_width == 50)

    app = MarkdownViewer(cli_args=Namespace(file=[str(README)]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        nav = app.screen.query_one("Navigation")
        check("nav: remembered width", nav.styles.width.value == 50, str(nav.styles.width))
        await pilot.press("ctrl+l")
        await pilot.pause(0.5)
        footer = " ".join(str(k.description) for k in app.screen.query("ActionKey"))
        check("nav: back and forward in footer", "Back" in footer and "Forward" in footer, footer)
        check("nav: no dock toggle", "Dock" not in footer, footer)
        check("nav: no About in footer", "About" not in footer, footer)

        edge = app.screen.query_one("NavigationEdge")
        check("nav: edge draws no text", not str(edge.render()).strip(), repr(str(edge.render())))
        x, y = edge.region.x, edge.region.y + 5
        await pilot.mouse_down(offset=(x, y))
        await pilot.hover(offset=(x + 15, y))
        await pilot.mouse_up(offset=(x + 15, y))
        await pilot.pause(0.3)
        check("nav: drag widens", nav.outer_size.width == 65, str(nav.outer_size.width))
        check("nav: width saved", load_config().navigation_width == 65, str(load_config().navigation_width))
        await pilot.mouse_down(offset=(nav.region.right - 1, y))
        await pilot.hover(offset=(2, y))
        await pilot.mouse_up(offset=(2, y))
        await pilot.pause(0.3)
        check("nav: narrowest is 20", nav.outer_size.width == 20, str(nav.outer_size.width))

        await pilot.press("f1")
        await pilot.pause(0.5)
        help_text = app.screen.query_one("Markdown").source
        check("help: About at the top", help_text.startswith("# Help\n\n## About"), help_text[:30])
        await pilot.press("escape")

    # A width saved on a wider terminal still leaves the document its 20 columns.
    config_file().write_text('{"navigation_width": 500}')
    load_config.cache_clear()
    app = MarkdownViewer(cli_args=Namespace(file=[str(README)]))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(1)
        nav = app.screen.query_one("Navigation")
        check("nav: saved width clamped", nav.styles.width.value == 100, str(nav.styles.width))


async def find_and_reload() -> None:
    """ctrl+f finds and steps through matches; a file changed on disk redraws in place."""
    docs = Path(tempfile.mkdtemp())
    page = docs / "page.md"
    body = "\n\n".join(f"Paragraph {n} of filler text." for n in range(60))
    page.write_text(f"# Top\n\nA needle here.\n\n{body}\n\nAnother needle, far down.\n\n```\n" + "code\n" * 40 + "needle in code\n```\n")
    app = MarkdownViewer(cli_args=Namespace(file=[str(page)]))
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause(1)
        viewer = app.screen.query_one("Viewer")
        await pilot.press("ctrl+f")
        for ch in "NEEDLE":
            await pilot.press(ch)
        await pilot.pause(0.5)
        label = app.screen.query_one("FindBar #count")
        check("find: counts matches, case ignored", str(label.content) == "1 of 3", str(label.content))
        await pilot.press("enter")
        await pilot.pause(0.5)
        check("find: enter steps", str(label.content) == "2 of 3", str(label.content))
        check("find: scrolls to the match", viewer.scroll_y > 0, str(viewer.scroll_y))
        await pilot.press("enter")
        await pilot.pause(0.5)
        fence = app.screen.query_one("MarkdownFence")
        check("find: a match deep in a code block is in view",
              viewer.content_region.y <= fence.region.y + 41 < viewer.content_region.bottom,
              f"fence at {fence.region.y}, view {viewer.content_region}")
        await pilot.press("up")
        await pilot.pause(0.3)
        check("find: up steps back", str(label.content) == "2 of 3", str(label.content))
        para = next(p for p in app.screen.query("MarkdownParagraph") if "needle here" in p._content.plain)
        check("find: highlighted", len(para._content.spans) > 0)
        await pilot.press("escape")
        await pilot.pause(0.3)
        check("find: escape clears highlights", not any(s.style and "e5c07b" in str(s.style) for s in para._content.spans))
        check("find: escape closes the bar", not app.screen.query_one("FindBar").has_class("-open"))

        viewer.scroll_to(y=20, animate=False)
        await pilot.pause(0.3)
        page.write_text(page.read_text().replace("# Top", "# Changed on disk"))
        await pilot.pause(2)
        h1 = app.screen.query("MarkdownH1").first()
        check("reload: picks up the edit", "Changed on disk" in h1._content.plain, h1._content.plain)
        check("reload: keeps scroll", viewer.scroll_y == 20, str(viewer.scroll_y))


asyncio.run(main())
asyncio.run(links())
asyncio.run(images())
asyncio.run(link_tooltips())
asyncio.run(session_history())
asyncio.run(tasks())
asyncio.run(startup())
asyncio.run(local_root())
asyncio.run(navigation())
asyncio.run(find_and_reload())
sys.exit(1 if FAILED else 0)
