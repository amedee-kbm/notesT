"""cards — a simple index-card tool that stores notes as markdown files.

Running ``cards`` with no subcommand launches the interactive TUI. The
subcommands (``add``, ``list``, ``view``, ``edit``, ``delete``, ``search``)
remain available for scripting and quick capture.
"""

from __future__ import annotations

import os
import sys
from typing import Optional

import click
import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.table import Table

from .storage import (
    Card,
    cards_dir,
    create_card,
    fmt_created,
    load_cards,
    matches,
    snippet,
    write_card,
)

# Force UTF-8 output so rich's box-drawing and markdown glyphs render on
# Windows, where stdout otherwise defaults to cp1252 (and crashes on Unicode).
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        pass

app = typer.Typer(
    help="A simple index-card tool. Run `cards` with no command to open the browser.",
    add_completion=False,
    invoke_without_command=True,
)

console = Console()


def resolve(ref: str, cards: list[Card]) -> Card:
    """Resolve a reference (a global list number or a slug) to a Card."""
    if ref.isdigit():
        idx = int(ref) - 1
        if 0 <= idx < len(cards):
            return cards[idx]
        raise typer.BadParameter(f"No card at number {ref}.")
    for c in cards:
        if c.slug == ref or c.slug == ref.removesuffix(".md"):
            return c
    raise typer.BadParameter(f"No card found for '{ref}'.")


@app.callback()
def main(ctx: typer.Context) -> None:
    """Open the interactive card browser when no subcommand is given."""
    if ctx.invoked_subcommand is not None:
        return
    from .tui import run_tui

    run_tui()


@app.command()
def add(title: Optional[str] = typer.Argument(None, help="Card title.")) -> None:
    """Create a new card. Prompts for the body (title is required)."""
    directory = cards_dir()

    while not (title and title.strip()):
        title = typer.prompt("Title")
    title = title.strip()

    eof = "Ctrl-Z then Enter" if os.name == "nt" else "Ctrl-D"
    typer.echo(f"Body (finish with {eof}, or leave empty):")
    body = sys.stdin.read()

    card = create_card(directory, title, body)
    typer.secho(f'Created "{card.title}"  ({card.slug}.md)', fg=typer.colors.GREEN)


@app.command("list")
def list_cards() -> None:
    """List all cards, newest first (plain table for scripting)."""
    cards = load_cards(cards_dir())
    if not cards:
        typer.echo("No cards yet. Add one with `cards add`.")
        return

    table = Table(show_header=True, header_style="bold")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("Title")
    table.add_column("Created", style="dim")
    for i, c in enumerate(cards, 1):
        table.add_row(str(i), c.title, fmt_created(c.created))
    console.print(table)


@app.command()
def view(ref: str = typer.Argument(..., help="Card slug or list number.")) -> None:
    """Render a card as markdown."""
    cards = load_cards(cards_dir())
    card = resolve(ref, cards)
    console.print(f"[bold]{card.title}[/bold]  [dim]{fmt_created(card.created)}[/dim]")
    console.rule(style="dim")
    if card.body.strip():
        console.print(Markdown(card.body))
    else:
        console.print("[dim](empty)[/dim]")


@app.command()
def edit(ref: str = typer.Argument(..., help="Card slug or list number.")) -> None:
    """Edit a card's body in your editor (title and slug are preserved)."""
    cards = load_cards(cards_dir())
    card = resolve(ref, cards)
    edited = click.edit(card.body, extension=".md")
    if edited is None:
        typer.echo("No changes made.")
        return
    write_card(card.path.parent, card.slug, card.title, card.created, edited)
    typer.secho(f'Updated "{card.title}"', fg=typer.colors.GREEN)


@app.command()
def delete(
    ref: str = typer.Argument(..., help="Card slug or list number."),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation."),
) -> None:
    """Delete a card (asks for confirmation unless --force)."""
    cards = load_cards(cards_dir())
    card = resolve(ref, cards)
    if not force and not typer.confirm(f'Delete "{card.title}"?'):
        typer.echo("Cancelled.")
        return
    card.path.unlink()
    typer.secho(f'Deleted "{card.title}"', fg=typer.colors.RED)


@app.command()
def search(query: str = typer.Argument(..., help="Case-insensitive text to find.")) -> None:
    """Search titles and bodies (case-insensitive substring)."""
    cards = load_cards(cards_dir())

    table = Table(show_header=True, header_style="bold")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("Title")
    table.add_column("Match", style="dim")

    hits = 0
    for i, c in enumerate(cards, 1):  # i is the global newest-first number
        if matches(c, query):
            hits += 1
            table.add_row(str(i), c.title, snippet(c.body, query))

    if not hits:
        typer.echo(f"No cards match '{query}'.")
        return
    console.print(table)


if __name__ == "__main__":
    app()
