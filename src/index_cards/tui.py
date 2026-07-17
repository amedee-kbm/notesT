"""Interactive full-screen browser for index cards, built with Textual.

Launched by running ``cards`` with no subcommand. Split-pane layout: a list of
cards on the left, a live markdown preview of the highlighted card on the right.
"""

from __future__ import annotations

from typing import Optional

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    Markdown,
    Static,
    TextArea,
)

from .storage import (
    Card,
    cards_dir,
    create_card,
    fmt_created,
    load_cards,
    matches,
    write_card,
)

HELP_TEXT = """\
[b]Navigation[/b]
  ↑ / ↓      Move the highlight
  Enter      Focus the preview to scroll a long card
  Esc        Preview → list, list → quit

[b]Actions[/b]
  /          Search / filter (Esc clears)
  a          Add a card
  e          Edit the highlighted card
  d          Delete the highlighted card
  q          Quit
  ?          This help
"""


class CardForm(ModalScreen[Optional[tuple[str, Card]]]):
    """Modal for adding a new card or editing an existing card's body."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel", priority=True),
        Binding("ctrl+s", "save", "Save", priority=True),
    ]

    def __init__(self, card: Optional[Card] = None) -> None:
        super().__init__()
        self.card = card

    def compose(self) -> ComposeResult:
        with Vertical(id="form"):
            if self.card is None:
                yield Label("New card", id="form-title")
                yield Input(placeholder="Title", id="form-title-input")
            else:
                yield Label(f"Edit “{self.card.title}”", id="form-title")
            yield TextArea(self.card.body if self.card else "", id="form-body")
            yield Label("Ctrl+S save · Esc cancel", classes="hint")

    def on_mount(self) -> None:
        if self.card is None:
            self.query_one("#form-title-input", Input).focus()
        else:
            self.query_one("#form-body", TextArea).focus()

    def action_save(self) -> None:
        directory = cards_dir()
        body = self.query_one("#form-body", TextArea).text
        if self.card is None:
            title = self.query_one("#form-title-input", Input).value.strip()
            if not title:
                self.app.bell()
                self.notify("Title is required.", severity="warning")
                return
            card = create_card(directory, title, body)
            self.dismiss(("added", card))
        else:
            write_card(
                self.card.path.parent,
                self.card.slug,
                self.card.title,
                self.card.created,
                body,
            )
            self.dismiss(("edited", self.card))

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmDelete(ModalScreen[bool]):
    """Yes/No confirmation before deleting a card (defaults to No)."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel", priority=True),
        Binding("q", "cancel", "Cancel", show=False),
    ]

    def __init__(self, card: Card) -> None:
        super().__init__()
        self.card = card

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(f"Delete “{self.card.title}”?", id="dialog-title")
            yield Label("This cannot be undone.", classes="hint")
            with Horizontal(id="dialog-buttons"):
                yield Button("No", variant="primary", id="no")
                yield Button("Yes, delete", variant="error", id="yes")

    def on_mount(self) -> None:
        self.query_one("#no", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

    def action_cancel(self) -> None:
        self.dismiss(False)


class HelpScreen(ModalScreen[None]):
    """Overlay listing the keybindings."""

    BINDINGS = [
        Binding("escape", "close", "Close", priority=True),
        Binding("question_mark", "close", "Close", show=False),
        Binding("q", "close", "Close", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="help"):
            yield Static(HELP_TEXT, id="help-body")
            yield Label("Press Esc to close", classes="hint")

    def action_close(self) -> None:
        self.dismiss()


class CardBrowser(App[None]):
    TITLE = "index-cards"

    CSS = """
    #main { height: 1fr; }
    #cards { width: 42%; }
    #preview-wrap { width: 1fr; padding: 0 1; border-left: solid $primary; }
    #search { dock: bottom; display: none; }
    #search.visible { display: block; }

    CardForm { align: center middle; }
    #form { width: 80%; height: 80%; padding: 1 2; border: thick $primary; background: $surface; }
    #form-body { height: 1fr; margin: 1 0; }

    ConfirmDelete { align: center middle; }
    #dialog { width: 54; height: auto; padding: 1 2; border: thick $error; background: $surface; }
    #dialog-buttons { height: auto; align: center middle; margin-top: 1; }
    #dialog-buttons Button { margin: 0 2; }

    HelpScreen { align: center middle; }
    #help { width: 60; height: auto; padding: 1 2; border: thick $primary; background: $surface; }

    .hint { color: $text-muted; }
    """

    BINDINGS = [
        Binding("slash", "search", "Search"),
        Binding("a", "add", "Add"),
        Binding("e", "edit", "Edit"),
        Binding("d", "delete", "Delete"),
        Binding("question_mark", "help", "Help"),
        Binding("q", "quit", "Quit"),
        Binding("escape", "back", "Back", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.all_cards: list[Card] = []
        self.filtered: list[Card] = []
        self.query: str = ""

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main"):
            yield DataTable(id="cards")
            with VerticalScroll(id="preview-wrap"):
                yield Markdown(id="preview")
        yield Input(placeholder="Search…", id="search")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#cards", DataTable)
        table.add_columns("Title", "Created")
        table.cursor_type = "row"
        table.zebra_stripes = True
        self.query_one("#preview-wrap", VerticalScroll).can_focus = True
        self.reload()
        table.focus()

    # -- data ----------------------------------------------------------------
    def reload(self, select_slug: Optional[str] = None) -> None:
        self.all_cards = load_cards(cards_dir())
        self.apply_filter(select_slug)

    def apply_filter(self, select_slug: Optional[str] = None) -> None:
        q = self.query.strip()
        self.filtered = [c for c in self.all_cards if not q or matches(c, q)]
        self.populate_table(select_slug)

    def populate_table(self, select_slug: Optional[str] = None) -> None:
        table = self.query_one("#cards", DataTable)
        table.clear()
        for c in self.filtered:
            table.add_row(c.title, fmt_created(c.created))
        if self.filtered:
            idx = 0
            if select_slug:
                for i, c in enumerate(self.filtered):
                    if c.slug == select_slug:
                        idx = i
                        break
            table.move_cursor(row=idx)
            self.update_preview(self.filtered[idx])
        else:
            msg = "_No matches._" if self.all_cards else "_No cards yet — press **a** to add one._"
            self.query_one("#preview", Markdown).update(msg)

    def update_preview(self, card: Card) -> None:
        body = card.body if card.body.strip() else "_(empty)_"
        md = f"# {card.title}\n\n*{fmt_created(card.created)}*\n\n---\n\n{body}"
        self.query_one("#preview", Markdown).update(md)

    def current_card(self) -> Optional[Card]:
        table = self.query_one("#cards", DataTable)
        row = table.cursor_row
        if 0 <= row < len(self.filtered):
            return self.filtered[row]
        return None

    # -- events --------------------------------------------------------------
    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if 0 <= event.cursor_row < len(self.filtered):
            self.update_preview(self.filtered[event.cursor_row])

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        self.query_one("#preview-wrap", VerticalScroll).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search":
            self.query = event.value
            self.apply_filter()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search":
            event.input.remove_class("visible")
            self.query_one("#cards", DataTable).focus()

    # -- actions -------------------------------------------------------------
    def action_search(self) -> None:
        search = self.query_one("#search", Input)
        search.add_class("visible")
        search.focus()

    def action_back(self) -> None:
        search = self.query_one("#search", Input)
        if search.has_class("visible"):
            search.value = ""
            search.remove_class("visible")
            self.query = ""
            self.apply_filter()
            self.query_one("#cards", DataTable).focus()
            return
        if self.focused is self.query_one("#preview-wrap", VerticalScroll):
            self.query_one("#cards", DataTable).focus()
            return
        self.exit()

    def action_add(self) -> None:
        def done(result: Optional[tuple[str, Card]]) -> None:
            if result:
                self.reload(select_slug=result[1].slug)

        self.push_screen(CardForm(), done)

    def action_edit(self) -> None:
        card = self.current_card()
        if card is None:
            return

        def done(result: Optional[tuple[str, Card]]) -> None:
            if result:
                self.reload(select_slug=card.slug)

        self.push_screen(CardForm(card=card), done)

    def action_delete(self) -> None:
        card = self.current_card()
        if card is None:
            return

        def done(confirmed: bool) -> None:
            if confirmed:
                try:
                    card.path.unlink()
                except FileNotFoundError:
                    pass
                self.reload()

        self.push_screen(ConfirmDelete(card), done)

    def action_help(self) -> None:
        self.push_screen(HelpScreen())


def run_tui() -> None:
    CardBrowser().run()
