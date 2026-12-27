#!/usr/bin/env python3
"""Erzeugt catalog.json (Format marktplatz-catalog v1) aus einem Faircamp 2.0 Ordner.

Liest nur, schreibt nur die Ausgabedatei:
  - site.eno, Homepage/catalog.eno, <release>/multitrack.eno (Faircamp 2.0)
  - Audio-Metadaten per ffprobe (Titel, Nummer, Datum, Dauer)
  - sonoverse.eno (Genres, Abo-Stufe, Eigentumscode)
  - optional einen fertigen Faircamp-Build, um Seiten- und Cover-Adressen zu prüfen

Beispiel:
  python3 generator/faircamp2catalog.py \
      --site ~/faircamp/my-site \
      --extra example/sonoverse.eno \
      --build ~/faircamp/build \
      --out catalog.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eno  # noqa: E402

FORMAT = "marktplatz-catalog"
VERSION = 1
GENERATOR = "faircamp2catalog 0.1"
AUDIO_EXT = {".flac", ".wav", ".mp3", ".ogg", ".opus", ".aif", ".aiff", ".m4a", ".alac"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


class GeneratorError(Exception):
    pass


def warn(msg: str) -> None:
    print(f"Hinweis: {msg}", file=sys.stderr)


def slugify(text: str) -> str:
    """Nachbau der Faircamp-Permalinks: klein, alles außer a-z0-9 wird Bindestrich."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return text.strip("-")


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    fmt = json.loads(out)["format"]
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    return {"duration": float(fmt.get("duration", 0)), "tags": tags}


def parse_date(value: str | None) -> str | None:
    """Nimmt '2026-01-19' oder '2026' und gibt ISO-Datum bzw. Jahr zurück."""
    if not value:
        return None
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    if re.fullmatch(r"\d{4}", value):
        return value
    return None


def absolute(base_url: str, path: str) -> str:
    return base_url.rstrip("/") + "/" + path.lstrip("/")


def find_cover(build: Path | None, permalink: str, base_url: str) -> str | None:
    if not build:
        return None
    d = build / permalink
    for size in ("480", "800", "320", "1024"):
        hits = sorted(d.glob(f"release_*_{size}.jpg"))
        if hits:
            return absolute(base_url, f"{permalink}/{hits[0].name}")
    return None


def find_image(build: Path | None, base_url: str) -> str | None:
    if not build:
        return None
    # Faircamp 2.0 legt das Homepage-Bild als artist_<hash>_fixed_480x203.jpg ab
    for pattern in ("homepage/artist_*_fixed_480x*.jpg", "homepage/artist_*_fluid_640x*.jpg",
                    "homepage/*_480*.jpg", "*_480*.jpg"):
        hits = sorted(build.glob(pattern))
        if hits:
            return absolute(base_url, str(hits[0].relative_to(build)))
    return None


def tracks_for(release_dir: Path) -> list[Path]:
    return sorted(p for p in release_dir.iterdir() if p.suffix.lower() in AUDIO_EXT)


def ohne_intern(obj):
    """Entfernt interne Felder (Präfix '_') vor dem Schreiben."""
    if isinstance(obj, dict):
        return {k: ohne_intern(v) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, list):
        return [ohne_intern(v) for v in obj]
    return obj


def build_catalog(site: Path, extra_path: Path, build: Path | None, stream_base: str | None = None) -> dict:
    site_eno = site / "site.eno"
    if not site_eno.exists():
        raise GeneratorError(f"{site_eno} fehlt, ist das ein Faircamp 2.0 Ordner?")
    site_cfg = eno.load(site_eno)
    extra = eno.load(extra_path)

    base_url = site_cfg.get("base_url")
    if not base_url:
        raise GeneratorError("base_url fehlt in site.eno")
    if not base_url.startswith("https://"):
        warn("base_url ist kein https, der Katalog wird das ablehnen")

    artist_id = extra.get("artist_id", "")
    if not ID_RE.match(artist_id):
        raise GeneratorError("artist_id in sonoverse.eno fehlt oder ist ungültig (a-z, 0-9, -)")

    home_cfg = {}
    for cand in site.glob("*/catalog.eno"):
        home_cfg = eno.load(cand)
        break

    try:
        price = round(float(extra.get("subscription_price_eur", "0")) * 100)
    except ValueError as exc:
        raise GeneratorError("subscription_price_eur ist keine Zahl") from exc
    preview_seconds = int(extra.get("preview_seconds", "0"))
    stream_base = "/" + (stream_base or extra.get("stream_base", "/stream/")).strip("/") + "/"
    standard_modus = extra.get("mode", "frei")
    default_genres = extra.get("genres", [])

    description = home_cfg.get("more", "")
    artist = {
        "id": artist_id,
        "name": home_cfg.get("title") or site_cfg.get("title") or artist_id,
        "ownership_code": extra.get("ownership_code", ""),
        "description": description,
        "image": find_image(build, base_url),
        "links": [{"title": t, "url": u} for t, u in MD_LINK.findall(description)],
        "genres": default_genres,
        "subscription": {
            "model": "artist",
            "tier": extra.get("subscription_tier", "standard"),
            "price": {"amount_cents": price, "currency": "EUR", "interval": "month"},
        },
    }

    releases = []
    for manifest in sorted(site.glob("**/multitrack.eno")):
        rdir = manifest.parent
        rcfg = eno.load(manifest)
        title = rcfg.get("title", rdir.name)
        permalink = rcfg.get("permalink") or slugify(title)
        section = extra.get("#" + permalink, {})
        if section.get("visibility") == "hidden" or rcfg.get("unlisted") is True:
            warn(f"{permalink} ist verborgen und wird ausgelassen")
            continue

        tracks = []
        for audio in tracks_for(rdir):
            meta = probe(audio)
            tags = meta["tags"]
            ttitle = tags.get("title") or audio.stem
            try:
                number = int(str(tags.get("tracknumber", "0")).split("/")[0])
            except ValueError:
                number = 0
            number = number or len(tracks) + 1
            tslug = f"{permalink}-{slugify(ttitle)}"
            if build and not (build / tslug).is_dir():
                warn(f"Track-Seite {tslug} nicht im Build gefunden")
            nn = f"{number:02d}"
            tracks.append({
                "_quelle": str(audio),
                "number": number,
                "title": ttitle,
                "url": absolute(base_url, tslug + "/"),
                "date": parse_date(tags.get("date")),
                "duration_seconds": round(meta["duration"], 1),
                "preview": (
                    {"url": absolute(base_url, f"{stream_base}{permalink}/{nn}/preview.mp3"),
                     "seconds": min(preview_seconds, int(meta["duration"]))}
                    if preview_seconds > 0 else None
                ),
                "stream": {
                    "id": f"{permalink}/{nn}",
                    "playlist": absolute(base_url, f"{stream_base}{permalink}/{nn}/index.m3u8"),
                },
            })
        tracks.sort(key=lambda t: t["number"])
        if not tracks:
            warn(f"{permalink} hat keine Audiodateien")
            continue
        dates = [t["date"] for t in tracks if t["date"]]
        releases.append({
            "id": permalink,
            "title": title,
            "url": absolute(base_url, permalink + "/"),
            "cover": {
                "url": find_cover(build, permalink, base_url),
                "description": rcfg.get("cover_description"),
            },
            "description": rcfg.get("more", ""),
            "genres": section.get("genres", default_genres),
            "date": max(dates) if dates else None,
            "visibility": "public",
            # frei = volle Tracks auch frei auf der Faircamp-Seite, vorschau = dort nur Vorschauen
            "mode": "preview" if section.get("mode", standard_modus) == "vorschau" else "free",
            "duration_seconds": round(sum(t["duration_seconds"] for t in tracks), 1),
            "tracks": tracks,
        })
    releases.sort(key=lambda r: (r["date"] or "", r["id"]), reverse=True)

    return {
        "format": FORMAT,
        "version": VERSION,
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "generator": GENERATOR,
        "portal": {
            "base_url": base_url,
            "title": site_cfg.get("title"),
            "language": site_cfg.get("language", "en"),
            "stream_base": absolute(base_url, stream_base),
            "access_endpoint": absolute(base_url, extra.get("access_endpoint", "/zugang")),
        },
        "artist": artist,
        "releases": releases,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True, type=Path, help="Faircamp 2.0 Ordner mit site.eno (wird nur gelesen)")
    ap.add_argument("--extra", type=Path, help="sonoverse.eno (Standard: <site>/sonoverse.eno, sonst die alte marktplatz.eno)")
    ap.add_argument("--build", type=Path, help="fertiger Faircamp-Build zum Prüfen von Adressen (wird nur gelesen)")
    ap.add_argument("--out", type=Path, default=Path("catalog.json"))
    args = ap.parse_args(argv)

    extra = args.extra or eno.sonoverse_eno(args.site)
    if not extra.exists():
        print(f"Fehler: {extra} nicht gefunden", file=sys.stderr)
        return 2
    try:
        catalog = build_catalog(args.site.expanduser(), extra, args.build.expanduser() if args.build else None)
    except (GeneratorError, eno.EnoError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(ohne_intern(catalog), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    n = sum(len(r["tracks"]) for r in catalog["releases"])
    print(f"{args.out}: {len(catalog['releases'])} Releases, {n} Tracks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
