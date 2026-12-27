"""Kleiner, abhängigkeitsfreier Leser für das Eno-Format, so wie Faircamp es nutzt.

Unterstützt:
  key: wert            Feld
  key:                 Liste, gefolgt von Zeilen "- eintrag"
  -- key ... -- key    mehrzeiliger Block
  key                  Flag ohne Wert (z.B. clean_urls)
  # name               Abschnitt (nur in sonoverse.eno genutzt)
  > kommentar          Kommentar

Das ist bewusst kein vollständiger Eno-Parser, sondern deckt genau die
Konstrukte ab, die Faircamp-Manifeste und sonoverse.eno verwenden.
"""
from __future__ import annotations

import re
from pathlib import Path

_BLOCK = re.compile(r"^--\s*(\S.*?)\s*$")
_SECTION = re.compile(r"^(#+)\s*(\S.*?)\s*$")
_FIELD = re.compile(r"^([^:\-#>][^:]*?)\s*:\s*(.*?)\s*$")
_ITEM = re.compile(r"^-\s+(.*?)\s*$")


class EnoError(ValueError):
    pass


def sonoverse_eno(site: Path) -> Path:
    """Die sonoverse-Angaben neben der site.eno: sonoverse.eno (neuer Name, Ben 28.11.2026).
    Übergang: Gibt es nur die alte marktplatz.eno, wird die gelesen."""
    neu, alt = site / "sonoverse.eno", site / "marktplatz.eno"
    if not neu.exists() and alt.exists():
        print(f"Hinweis: {alt.name} gefunden, bitte in sonoverse.eno umbenennen (wird weiter gelesen).")
        return alt
    return neu


def parse(text: str) -> dict:
    """Liefert ein dict. Abschnitte landen unter dem Schlüssel '#<name>'."""
    root: dict = {}
    current = root
    lines = text.splitlines()
    i = 0
    list_key = None
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        i += 1
        if not line or line.startswith(">"):
            list_key = None if not line else list_key
            continue
        m = _BLOCK.match(line)
        if m:
            key = m.group(1)
            body = []
            while i < len(lines) and not (
                _BLOCK.match(lines[i].strip()) and _BLOCK.match(lines[i].strip()).group(1) == key
            ):
                body.append(lines[i])
                i += 1
            if i >= len(lines):
                raise EnoError(f"Block '-- {key}' wird nicht geschlossen")
            i += 1
            current[key] = "\n".join(body).strip("\n")
            list_key = None
            continue
        m = _SECTION.match(line)
        if m:
            current = {}
            root["#" + m.group(2)] = current
            list_key = None
            continue
        m = _ITEM.match(line)
        if m and list_key is not None:
            current[list_key].append(m.group(1))
            continue
        m = _FIELD.match(line)
        if m:
            key, value = m.group(1).strip(), m.group(2)
            if value == "":
                current[key] = []
                list_key = key
            else:
                current[key] = value
                list_key = None
            continue
        # Flag ohne Wert
        current[line] = True
        list_key = None
    return root


def load(path: Path) -> dict:
    return parse(Path(path).read_text(encoding="utf-8"))
