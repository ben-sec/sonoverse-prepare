"""Sprache von sonoverse-prepare (Ben, 27.12.2026): Englisch als Standard, Deutsch gleichwertig.

Deutsch, wenn die Systemsprache Deutsch ist (LC_ALL, LC_MESSAGES oder LANG beginnt mit „de“) oder mit
--lang de. Sonst Englisch. Antworten auf Ja/Nein-Fragen gehen in beiden Sprachen (j/ja/y/yes, n/nein/no).
"""
from __future__ import annotations

import os

SPRACHE = "en"
JA = ("j", "ja", "y", "yes")
NEIN = ("n", "nein", "no")


def aus_umgebung() -> str:
    for name in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        wert = os.environ.get(name, "")
        if wert:
            return "de" if wert.lower().startswith("de") else "en"
    return "en"


def setzen(wahl: str | None = None) -> str:
    global SPRACHE
    SPRACHE = wahl if wahl in ("de", "en") else aus_umgebung()
    return SPRACHE


def t(de: str, en: str) -> str:
    """Text in der gewählten Sprache."""
    return de if SPRACHE == "de" else en


def jn(vorschlag: bool) -> str:
    if SPRACHE == "de":
        return "[J/n]" if vorschlag else "[j/N]"
    return "[Y/n]" if vorschlag else "[y/N]"
