
<p align="center">
  <img src="frod.png" alt="Frod" width="300" align="center"/>
</p>

[![Discord](https://img.shields.io/discord/1026214085173461072)](https://discord.gg/Enf6Z3qhVr)



# Frod

Frod is a fork of [Frogmouth](https://github.com/Textualize/frogmouth), the Markdown viewer / browser
for your terminal by Textualize, built with [Textual](https://github.com/Textualize/textual).

It opens `*.md` files locally or via a URL, with a browser-like navigation stack, history, bookmarks
and a table of contents.

## How it differs from Frogmouth

- **Runs on current Textual (8.x)** instead of the 0.4x/0.5x upstream pins, which gives it
  mouse text selection: drag over the document and press <kbd>ctrl</kbd>+<kbd>c</kbd> to copy.
- **Frogmouth's look, kept**: Textual 1.0 restyled Markdown and replaced its colour palette.
  `frod/look.py` restores both — the old palette as the `frogmouth-dark` / `frogmouth-light`
  themes (<kbd>F10</kbd> switches), and the old heading boxes, green bullets and dimmed inline code.
- **Images in the page**: an image on a line of its own, or an HTML `<img>` tag (a README
  logo, with its `width` and centring), is drawn in the document — sharp
  where the terminal supports Kitty graphics or Sixel, in coloured blocks where it doesn't —
  and stays put when clicked. `frod/images.py`.
- **Links say where they go**: hovering a link shows its target behind an icon: 📄 Markdown
  (opens in Frod), 🌐 a web page (opens in your browser), 📎 another file (opens in its own app),
  § a section of this page, ⚠ a link Frod can't follow. It shows at once; set
  `link_tooltip_delay` (seconds) in `~/.config/frod/configuration.json` to wait first.
  `frod/links.py`, `frod/widgets/link_tip.py`.
- **To-do lists you can tick**: a `- [ ]` or `- [x]` bullet shows a box; clicking it ticks
  or clears the task and saves that to the file. Only a file on disk is written, and never
  one that has changed since it was opened (<kbd>ctrl</kbd>+<kbd>r</kbd> reloads). In a
  numbered list the box follows the number. `frod/tasks.py`.
- **The Files tab starts where you are**: at the top of the git repository holding the
  opened file, else that file's folder. With no file (or a URL) the same rule is applied to
  the folder Frod was launched from, and home is the last resort. Frogmouth always started
  at home. `starting_folder` in `frod/widgets/navigation_panes/local_files.py`.
- **A resizable navigation panel**: drag its inner edge; the width is remembered. It always
  docks left, and <kbd>ctrl</kbd>+<kbd>←</kbd>/<kbd>→</kbd> stay Back and Forward while it
  has focus. About is the top of Help (<kbd>F1</kbd>).
- **Find in page**: <kbd>ctrl</kbd>+<kbd>f</kbd> highlights every match (case ignored);
  <kbd>enter</kbd> or <kbd>↓</kbd> steps to the next, <kbd>↑</kbd> back, <kbd>esc</kbd>
  closes. Tables aren't searched. `frod/find.py`.
- **Live reload**: a document from disk is redrawn when its file changes, staying where you
  were scrolled to. Checked once a second; `frod/widgets/viewer.py`.
- **Its own state**: config in `~/.config/frod/`, bookmarks and history in `~/.local/share/frod/`.
  Frogmouth's `textualize/frogmouth` directories are never read or written.

## Installing

Requires Python 3.9 or above.

```
pipx install --editable .
```

Run it from a clone of this repo. `--editable` means a change to the source is live on the next run, with no reinstall.

## Running

```
frod README.md
```

## Trying it

`frod samples/README.md` opens a folder of linked documents: each kind of link Frod
should handle, and every Markdown element the look restyles.

## Checking it

```
python tests/smoke.py
```

Drives the app headless — opens a file, every pane and dialog, a drag selection, the restored
look and the theme toggle, an omnibox command — with XDG directories in a temp dir, so it never touches real state.

You can navigate with the mouse or the keyboard.
Use <kbd>tab</kbd> and <kbd>shift</kbd>+<kbd>tab</kbd> to navigate between the various controls on screen.

## Features

You can load README files direct from GitHub repositories with the `gh` command.
Use the following syntax:

```
frod gh textualize/textual
```

This also works with the address bar in the app.
See the help (<kbd>F1</kbd>) in the app for details.

## Follow this project

If this app interests you, you may want to join the Textual [Discord server](https://discord.gg/Enf6Z3qhVr).
