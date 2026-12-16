# Frod ChangeLog

## [0.10.0] - 2026-12-10

Forked from [Frogmouth](https://github.com/Textualize/frogmouth) 0.9.2 plus its unreleased changes.

### Changed

- Runs on Textual 8, which brings mouse text selection: drag to select, `ctrl+c` to copy.
- Frogmouth's look kept on the new Textual: its colours, boxed headings, green bullets.
- Config, bookmarks and history live in `frod` directories of their own.
- About is the top of Help (`F1`); `F2` is gone, and the `about` command opens Help.
- Navigation always docks left; the dock toggle (`\`) is gone, and `ctrl+left`/`ctrl+right`
  are Back and Forward even with the panel focused.

### Added

- Images on a line of their own are drawn in the document, at their natural size or the
  page width, whichever is smaller. Clicking one does nothing. Images in
  a sentence, remote images and missing files keep the clickable placeholder.
- HTML `<img>` tags pointing at local files are drawn too, honouring `width` and
  `align="center"`, so a README's logo shows. The rest of HTML is still skipped.
- Back and Forward in the footer, greyed out when there is nowhere to go. They cover
  this session only: Back stops at the first page opened. Earlier sessions stay in the
  History pane (`ctrl+y`).
- The footer lists each action as `Name (key)`, with a heavy rule between them.
- Hovering a link shows its target in an outlined tooltip, with an icon for its kind: 📄 Markdown
  (opens in Frod), 🌐 web page (opens in the browser), 📎 other file, § section of this page,
  ⚠ a link Frod can't follow. It shows at once; `link_tooltip_delay` in the config sets a wait.
- Task lists: `- [ ]` and `- [x]` items, bulleted or numbered, show a box that ticks on a
  click, saved to the file on disk. A file changed since it was opened is left alone.
- The Files tab (formerly Local) starts at the top of the git repository holding the opened file, else its
  folder, else the launch folder, rather than always at home.
- The navigation panel's inner edge can be dragged to resize it; the width is remembered.
- Find in page (`ctrl+f`): every match highlighted, `enter`/`↓` next, `↑` previous.
- Live reload: a document on disk is redrawn when the file changes, keeping the scroll position.

### Fixed

- Opening a file, or reopening the last one, no longer flashes the welcome page first.
  The welcome shows only when there is nothing to open.
- A link to another local Markdown file no longer also opens in the browser.
- `F10` switches between dark and light again.

# Frogmouth ChangeLog

Upstream's history, up to the fork.

## Unreleased (at the fork)

### Added

- Front matter is now ignored when viewing a file.
  [#15](https://github.com/Textualize/frogmouth/issues/15)
- Added support for jumping to an internal anchor.
  [#91](https://github.com/Textualize/frogmouth/issues/91)

## [0.9.2] - 2023-11-28

### Changed

- Bumped to Textual v0.41.0.

## [0.9.1] - 2023-11-02

### Changed

- Bumped to Textual v0.41.0.

## [0.9.0] - 2023-08-07

### Fixed

- Fixed local documents no longer loading.
  [#74](https://github.com/Textualize/frogmouth/issues/74)

## [0.8.0] - 2023-07-20

### Changed

- Updated to work with [Textual](https://github.com/Textualize/textual)
  v0.30.0 or greater.

### Fixed

- Fixed the look and scrolling of the history navigation pane after recent
  changes to base Textual styling broke it.
  [#66](https://github.com/Textualize/frogmouth/issues/66)
- Fixed the look and scrolling of the bookmark navigation pane after recent
  changes to base Textual styling broke it.
  [#66](https://github.com/Textualize/frogmouth/issues/66)

## [0.7.0] - 2023-06-27

### Added

- Added support for using <kbd>Ctrl</kbd>+<kbd>r</kbd> to reload the current
  document.

### Fixed

- Added some extra error capture when attempting to build a forge URL while
  inferring the main branch name.
- Fixed following local file links where the file is document-relative and
  you're visiting with a CWD other than the document's.
  [#52](https://github.com/Textualize/frogmouth/issues/52)

## [0.6.0] - 2023-05-24

### Added

- Added Codeberg as a recognised forge for the "forge quick view".

### Changed

- Relaxed the required [Textual](https://github.com/Textualize/textual)
  dependency version requirement.

## [0.5.0] - 2023-05-08

### Changed

- Updated to work with [Textual](https://github.com/Textualize/textual) v0.24.0.

### Added

- Added a `changelog` command -- loads the Frogmouth ChangeLog from the
  repository for viewing.
- Added the ability to delete a single item of history from the history
  list. ([#34](https://github.com/Textualize/frogmouth/pull/34))
- Added the ability to clear down the whole of history.
  ([#34](https://github.com/Textualize/frogmouth/pull/34))
- Added toggling the navigation sidebar between left or right dock.
  ([#37](https://github.com/Textualize/frogmouth/pull/37))

### Changed

- Calling any navigation pane is now a toggle operation. If it isn't
  visible, it's made visible; if it's visible, the navigation sidebar is
  closed.

## [0.4.0] - 2023-05-03

### Added

- Added support for using <kbd>j</kbd> and <kbd>k</kbd> to scroll through
  the document.
- Added support for using <kbd>w</kbd> and <kbd>s</kbd> to scroll through the document.
- Added support for <kbd>space</kbd> to scroll through the document.
- Added <kbd>:</kbd> as a keypress for quickly getting to the input bar.
  ([#19](https://github.com/Textualize/frogmouth/pull/19))

### Changed

- Internal changes to the workings of the input dialogs, using the newer
  Textual screen result returning facility.
  ([#23](https://github.com/Textualize/frogmouth/pull/23))

## [0.3.2] - 2023-04-30

- Initial release
