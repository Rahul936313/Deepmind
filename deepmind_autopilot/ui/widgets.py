"""Small widget helpers."""

from __future__ import annotations

import customtkinter as ctk

from deepmind_autopilot.ui.theme import ACCENT, ACCENT_HOVER, BORDER, CARD, FONT, FONT_BOLD, INPUT, MUTED, TEXT


def card(master) -> ctk.CTkFrame:
    return ctk.CTkFrame(master, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)


def title(master, text: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=text, font=("Segoe UI", 26, "bold"), text_color=TEXT, anchor="w")


def subtitle(master, text: str, wraplength: int = 820) -> ctk.CTkLabel:
    return ctk.CTkLabel(
        master,
        text=text,
        font=FONT,
        text_color=MUTED,
        anchor="w",
        justify="left",
        wraplength=wraplength,
    )


def section(master, text: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=text, font=FONT_BOLD, text_color=TEXT, anchor="w")


def primary(master, text: str, command) -> ctk.CTkButton:
    return ctk.CTkButton(
        master,
        text=text,
        command=command,
        font=FONT_BOLD,
        fg_color=ACCENT,
        hover_color=ACCENT_HOVER,
        text_color="#081018",
        corner_radius=10,
        height=36,
    )


def secondary(master, text: str, command) -> ctk.CTkButton:
    return ctk.CTkButton(
        master,
        text=text,
        command=command,
        font=FONT,
        fg_color=INPUT,
        hover_color=BORDER,
        text_color=TEXT,
        border_width=1,
        border_color=BORDER,
        corner_radius=10,
        height=36,
    )


def textbox(master, height: int = 180) -> ctk.CTkTextbox:
    return ctk.CTkTextbox(
        master,
        height=height,
        font=("Cascadia Mono", 13),
        fg_color=INPUT,
        text_color=TEXT,
        border_color=BORDER,
        border_width=1,
        corner_radius=10,
        wrap="word",
    )


def entry(master, placeholder: str = "", *, password: bool = False) -> ctk.CTkEntry:
    return ctk.CTkEntry(
        master,
        placeholder_text=placeholder,
        font=FONT,
        fg_color=INPUT,
        text_color=TEXT,
        border_color=BORDER,
        height=36,
        show="*" if password else "",
    )


def set_text(widget: ctk.CTkTextbox, value: str) -> None:
    widget.delete("1.0", "end")
    widget.insert("1.0", value)
