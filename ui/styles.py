"""All ttk styles in one place."""
from tkinter import ttk

import config


def _fixed_map(style, option):
    # Workaround for a Tk bug where Treeview tag colours are ignored.
    return [e for e in style.map("Treeview", query_opt=option)
            if e[:2] != ("!disabled", "!selected")]


def setup_style(root) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    f = config.FONT_FAMILY

    style.configure("TFrame", background=config.COLOR_BG)
    style.configure("TLabel", background=config.COLOR_BG,
                    foreground=config.COLOR_TEXT, font=(f, 10))
    style.configure("Muted.TLabel", foreground=config.COLOR_MUTED)
    style.configure("Error.TLabel", foreground=config.COLOR_DANGER)
    style.configure("TCheckbutton", background=config.COLOR_BG, font=(f, 10))

    style.configure("Card.TLabelframe", background=config.COLOR_CARD,
                    bordercolor="#D5DBE3", relief="solid")
    style.configure("Card.TLabelframe.Label", background=config.COLOR_CARD,
                    foreground=config.COLOR_TEXT, font=(f, 11, "bold"))
    style.configure("Card.TFrame", background=config.COLOR_CARD)
    style.configure("Card.TLabel", background=config.COLOR_CARD)
    style.configure("CardMuted.TLabel", background=config.COLOR_CARD,
                    foreground=config.COLOR_MUTED)

    style.configure("Header.TFrame", background=config.COLOR_HEADER_BG)
    style.configure("Header.TLabel", background=config.COLOR_HEADER_BG,
                    foreground="#FFFFFF", font=(f, 10))

    style.configure("TButton", font=(f, 10), padding=(12, 6))
    style.configure("Primary.TButton", background=config.COLOR_PRIMARY,
                    foreground="#FFFFFF", font=(f, 10, "bold"))
    style.map("Primary.TButton",
              background=[("active", config.COLOR_PRIMARY_DARK),
                          ("disabled", "#9CA3AF")])
    style.configure("Success.TButton", background=config.COLOR_SUCCESS,
                    foreground="#FFFFFF", font=(f, 10, "bold"))
    style.map("Success.TButton",
              background=[("active", "#166534"), ("disabled", "#9CA3AF")])
    style.configure("Finish.TButton", background=config.COLOR_SUCCESS,
                    foreground="#FFFFFF", font=(f, 18, "bold"), padding=(30, 8))
    style.map("Finish.TButton",
              background=[("active", "#166534"), ("disabled", "#9CA3AF")])
    style.configure("TEntry", padding=4)
    style.configure("TCombobox", padding=4)

    style.configure("Treeview", rowheight=26, font=(f, 10),
                    background=config.COLOR_CARD, fieldbackground=config.COLOR_CARD)
    style.configure("Treeview.Heading", font=(f, 10, "bold"))
    style.map("Treeview", foreground=_fixed_map(style, "foreground"),
              background=_fixed_map(style, "background"))