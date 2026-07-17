# notesT

A simple command-line note taking tool. Each card is a plain markdown file with
YAML front matter, stored in a single directory — human-readable, greppable, and
easy to back up or sync. Inspired by [Zettelkasten](https://en.wikipedia.org/wiki/Zettelkasten),
each note should ideally record one small piece of information.

## Install

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```sh
uv sync             # set up the environment
```

To install `cards` as a global command:

```sh
uv tool install .
```

## Where cards live

By default, cards are stored in `~/.index-cards/`. Override the location with an
environment variable:

```sh
export INDEX_CARDS_DIR=/path/to/your/cards
```

Each card is a file named after a slug of its title (e.g. `my-first-card.md`).
Duplicate titles get a numeric suffix (`my-first-card-2.md`).

## Card format

```markdown
---
title: My First Card
created: '2026-07-17T22:44:17'
---

The body of the card, in markdown.
```

## Interactive browser

Run `cards` with no arguments to open a full-screen browser (built with
[Textual](https://textual.textualize.io/)): a list of cards on the left and a
live markdown preview of the highlighted card on the right.

| Key | Action |
|-----|--------|
| `↑` / `↓` | Move the highlight (preview updates live) |
| `Enter` | Focus the preview to scroll a long card |
| `Esc` | Preview → list; list → quit; also clears an active search |
| `/` | Search / filter as you type |
| `a` | Add a card (title + body editor; `Ctrl+S` saves, `Esc` cancels) |
| `e` | Edit the highlighted card's body |
| `d` | Delete the highlighted card (confirmation, defaults to No) |
| `q` | Quit |
| `?` | Show the keybinding help overlay |

## Commands

The subcommands remain available for scripting and quick capture from the shell:

| Command | Description |
|---------|-------------|
| `cards add [TITLE]` | Create a card. Prompts for the title if omitted, then reads the body from stdin (finish with Ctrl-Z⏎ on Windows, Ctrl-D elsewhere). The body may be empty. |
| `cards list` | List all cards, newest first, numbered (plain table, safe to pipe). |
| `cards view <REF>` | Render a card as markdown. |
| `cards edit <REF>` | Open the card's body in your `$EDITOR` (Notepad on Windows if unset). Title and slug are preserved. |
| `cards delete <REF>` | Delete a card. Confirms first unless `--force`/`-f`. |
| `cards search <QUERY>` | Case-insensitive substring search over titles and bodies. |

`<REF>` is either a card's slug or its number from `cards list`. The number is a
convenience that reflects a card's position in the newest-first ordering, so it
can change as cards are added or removed; the slug is the stable identifier.

## Examples

```sh
cards                                          # open the interactive browser
cards add "A brilliant line I read today"      # type the body, then Ctrl-Z⏎ (Windows)
cards list
cards view 1
cards view meeting-notes
cards search budget
cards edit meeting-notes
cards delete 1
```
