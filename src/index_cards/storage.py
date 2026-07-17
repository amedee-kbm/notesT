"""Storage layer for index cards: reading, writing, and locating card files.

A card is a markdown file with YAML front matter (``title``, ``created``) stored
in the cards directory (``~/.index-cards/`` by default, overridable via the
``INDEX_CARDS_DIR`` environment variable).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml


def cards_dir() -> Path:
    """Return the directory cards live in, creating it if needed."""
    override = os.environ.get("INDEX_CARDS_DIR")
    base = Path(override).expanduser() if override else Path.home() / ".index-cards"
    base.mkdir(parents=True, exist_ok=True)
    return base


def slugify(title: str) -> str:
    """Turn a title into a filename-safe slug."""
    s = title.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)      # drop punctuation
    s = re.sub(r"[\s_]+", "-", s)       # spaces/underscores -> hyphen
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "card"


def unique_slug(base_slug: str, directory: Path) -> str:
    """Return base_slug, or base_slug-2, -3, ... if the file already exists."""
    slug = base_slug
    n = 2
    while (directory / f"{slug}.md").exists():
        slug = f"{base_slug}-{n}"
        n += 1
    return slug


@dataclass
class Card:
    slug: str
    path: Path
    title: str
    created: str
    body: str


def write_card(directory: Path, slug: str, title: str, created: str, body: str) -> Path:
    """Write a card to disk as YAML front matter + markdown body."""
    front = yaml.safe_dump(
        {"title": title, "created": created},
        sort_keys=False,
        allow_unicode=True,
    )
    body = body.rstrip("\n")
    text = f"---\n{front}---\n\n{body}\n" if body else f"---\n{front}---\n"
    path = directory / f"{slug}.md"
    path.write_text(text, encoding="utf-8")
    return path


def create_card(directory: Path, title: str, body: str) -> Card:
    """Create and persist a new card with a fresh slug and timestamp."""
    created = datetime.now().isoformat(timespec="seconds")
    slug = unique_slug(slugify(title), directory)
    path = write_card(directory, slug, title, created, body)
    return Card(slug=slug, path=path, title=title, created=created, body=body)


def parse_card(path: Path) -> Card:
    """Parse a card file into a Card, tolerating missing front matter."""
    text = path.read_text(encoding="utf-8")
    front: dict = {}
    body = text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            front = yaml.safe_load(parts[1]) or {}
            body = parts[2].lstrip("\n")
    title = str(front.get("title") or path.stem)
    created = str(front.get("created") or "")
    return Card(slug=path.stem, path=path, title=title, created=created, body=body)


def load_cards(directory: Path) -> list[Card]:
    """Load every card, newest-first (by created, then slug)."""
    cards = [parse_card(p) for p in directory.glob("*.md")]
    cards.sort(key=lambda c: (c.created, c.slug), reverse=True)
    return cards


def matches(card: Card, query: str) -> bool:
    """Case-insensitive substring match over title and body."""
    q = query.lower()
    return q in card.title.lower() or q in card.body.lower()


def fmt_created(created: str) -> str:
    """Human-friendly created timestamp."""
    return created.replace("T", " ") if created else "—"


def snippet(body: str, query: str, width: int = 60) -> str:
    """First body line matching query, else first non-empty line."""
    q = query.lower()

    def clip(line: str) -> str:
        line = line.strip()
        return line[: width - 1] + "…" if len(line) > width else line

    for line in body.splitlines():
        if q in line.lower():
            return clip(line)
    for line in body.splitlines():
        if line.strip():
            return clip(line)
    return ""
