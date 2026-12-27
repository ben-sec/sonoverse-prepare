#!/usr/bin/env python3
"""sonoverse-prepare: bereitet eine fertig gebaute Faircamp-Seite für Sonoverse vor und lädt sie auf Wunsch hoch.

Früher sonoverse-paket.

Für jedes Release fragt das Skript: „Möchtest du die Songs schützen?“

  Nein (Standard)  Die Seite bleibt, wie sie ist. Sonoverse spielt die vorhandenen Dateien der
                   Faircamp-Seite direkt ab. Kein zusätzlicher Speicherplatz, keine Webserver-Einstellung.
                   Pässe und Vorschau gelten nur innerhalb von Sonoverse: Auf der Faircamp-Seite bleiben die
                   Songs frei hörbar.
  Ja               Die offenen Audiodateien des Release fehlen im Upload-Paket. Stattdessen liegen dort
                   verschlüsselte Songs (HLS, AES-128) und eine kurze Vorschau. Den Schlüssel gibt Sonoverse
                   nur an Hörer mit Zugang heraus. Auf der Faircamp-Seite steht statt des Players ein Knopf
                   „Auf Sonoverse anhören“. Der Webserver muss Sonoverse das Lesen erlauben (CORS).

Liest den Faircamp-Ordner (--site) und den fertigen Build (--build) nur. Ergebnis in --out:

  <out>/upload/              vollständige Seite zum Hochladen (statt des normalen Builds)
  <out>/upload/sonoverse.json            Katalogdatei für Sonoverse
  <out>/upload/sonoverse/stream/...      verschlüsselte Songs und Vorschauen (nur bei geschützten Releases)
  <out>/upload/sonoverse/.htaccess       CORS-Freigabe für Apache (nur bei geschützten Releases)
  <out>/auswahl.json         deine Antworten, beim nächsten Lauf als Vorschlag
  <out>/.schluessel/         Schlüssel der geschützten Songs. NICHT hochladen, gut aufheben.
  <out>/.stream/             Zwischenspeicher der verschlüsselten Songs (spart Zeit beim nächsten Lauf)

Dateien aus dem Build werden, wo möglich, als harte Verknüpfung übernommen (kein doppelter Platz auf
deinem Rechner). Geänderte Seiten schreibt das Skript als neue Dateien; der Build bleibt unverändert.

Beispiel:
  ./sonoverse-prepare --site ~/faircamp/my-site --build ~/faircamp/build --out ~/sonoverse-package
Am Ende fragt das Skript, ob es die Seite gleich hochladen soll (FTP mit TLS oder SSH), siehe hochladen.py.
Nur hochladen, ohne neu zu erzeugen: --upload-only
Ohne Rückfragen: --protect none | all | <release>,<release>
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eno  # noqa: E402
import sprache  # noqa: E402
from sprache import t  # noqa: E402

t_ = t
import hochladen  # noqa: E402
from faircamp2catalog import GeneratorError, build_catalog, ohne_intern  # noqa: E402

FORMAT_VERSION = 2
GENERATOR = "sonoverse-prepare 1.1"
# Alles, worüber sich ein Song herunterladen oder abspielen ließe
OFFEN = {".mp3", ".opus", ".ogg", ".oga", ".flac", ".wav", ".aif", ".aiff", ".m4a", ".aac", ".alac",
         ".zip", ".m3u", ".m3u8", ".pls"}
TEXT = {".html", ".htm", ".rss", ".atom", ".xml", ".json", ".m3u", ".m3u8", ".pls", ".txt"}
AUDIO_BLOCK = re.compile(r"<audio\b[^>]*>.*?</audio>\s*", re.S | re.I)
VERWEIS = re.compile(r"""(?:src|href|url)\s*=\s*["']([^"']+)["']|<(?:enclosure|link)[^>]*?(?:url|href)=["']([^"']+)["']""", re.I)
TITEL_LINK = re.compile(r'<a class="title"[^>]*href="([^"]+)"')
LISTEN_KNOPF = re.compile(r'<button class="emphasized listen"[^>]*>.*?</button>', re.S)

KNOPF = {
    "de": ("Auf Sonoverse anhören", "Die Songs dieses Releases sind auf Sonoverse zu hören."),
    "en": ("Listen on Sonoverse", "The songs of this release can be heard on Sonoverse."),
}
STIL = """<style>/* sonoverse-paket */
.sonoverse-hinweis{margin:1.5rem 0;padding:1rem 1.2rem;border:1px solid currentColor;border-radius:.6rem}
.sonoverse-hinweis p{margin:0 0 .6rem}
.sonoverse-knopf,.actions a.sonoverse-knopf{display:inline-block;padding:.45rem 1rem;border-radius:.4rem;background:#8fd6c0!important;color:#101318!important;
text-decoration:none;font-weight:600;white-space:nowrap}
.sonoverse-geschuetzt .track_playback,.sonoverse-geschuetzt .docked_player,.sonoverse-geschuetzt .waveform input{display:none!important}
</style>"""


class PaketFehler(Exception):
    pass


# ---------------------------------------------------------------- Hilfen

ERKLAERUNG = {
    "de": """
Für jedes Release fragt das Werkzeug: „Möchtest du die Songs schützen?“

  Nein (Standard)  Die Seite bleibt, wie sie ist. Sonoverse spielt die vorhandenen Dateien deiner
                   Faircamp-Seite direkt ab. Kein zusätzlicher Speicherplatz, keine Webserver-Einstellung.
                   Pässe und Vorschau gelten nur innerhalb von Sonoverse: Auf deiner Faircamp-Seite bleiben
                   die Songs frei hörbar.
  Ja               Die offenen Audiodateien des Release fehlen im Upload-Paket. Stattdessen liegen dort
                   verschlüsselte Songs und eine kurze Vorschau. Den Schlüssel gibt Sonoverse nur an Hörer
                   mit Zugang heraus. Auf deiner Faircamp-Seite steht statt des Players ein Knopf
                   „Auf Sonoverse anhören“. Dein Webserver muss Sonoverse das Lesen erlauben (CORS).
""",
    "en": """
For each release the tool asks: "Do you want to protect the songs?"

  No (default)  Your site stays as it is. Sonoverse plays the existing files of your Faircamp site
                directly. No extra storage, no web server setting. Passes and previews only apply within
                Sonoverse: on your Faircamp site the songs remain freely playable.
  Yes           The open audio files of the release are left out of the upload package. Instead it
                contains encrypted songs and a short preview. Sonoverse only hands out the key to listeners
                with access. On your Faircamp site, a "Listen on Sonoverse" button replaces the player.
                Your web server must allow Sonoverse to read the files (CORS).
""",
}


def frage_ja(text: str, vorschlag: bool) -> bool:
    while True:
        antwort = input(f"{text} {sprache.jn(vorschlag)} ").strip().lower()
        if not antwort:
            return vorschlag
        if antwort in sprache.JA:
            return True
        if antwort in sprache.NEIN:
            return False
        print(t("Bitte j oder n eingeben.", "Please enter y or n."))


def verknuepfen(quelle: str, ziel: str) -> None:
    """Harte Verknüpfung statt Kopie, sonst normale Kopie (anderes Laufwerk, Windows-Ordner …)."""
    try:
        os.link(quelle, ziel)
    except OSError:
        shutil.copy2(quelle, ziel)


def neu_schreiben(pfad: Path, text: str) -> None:
    """Schreibt als neue Datei (löst eine harte Verknüpfung), damit der Build unverändert bleibt."""
    tmp = pfad.with_name(pfad.name + ".sonoverse-tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, pfad)


def innerhalb(pfad: Path, ordner: Path) -> bool:
    try:
        pfad.relative_to(ordner)
        return True
    except ValueError:
        return False


def ziel_aus_verweis(datei: Path, verweis: str, wurzel: Path, base_url: str) -> Path | None:
    """Verweis aus einer Seite in einen Pfad im Upload-Ordner umrechnen (nur eigene Adressen)."""
    verweis = html.unescape(verweis.strip())
    if verweis.startswith(("data:", "mailto:", "javascript:", "#")):
        return None
    if verweis.startswith(("http://", "https://", "//")):
        if verweis.startswith("//"):
            verweis = "https:" + verweis
        basis = base_url.rstrip("/") + "/"
        if not verweis.startswith(basis):
            return None
        rel = verweis[len(basis):]
        return (wurzel / unquote(urlsplit("/" + rel).path).lstrip("/")).resolve()
    pfad = unquote(urlsplit(verweis).path)
    if pfad.startswith("/"):
        return (wurzel / pfad.lstrip("/")).resolve()
    return (datei.parent / pfad).resolve()


# ---------------------------------------------------------------- Schritte

def releases_waehlen(catalog: dict, auswahl_datei: Path, schuetzen: str | None) -> dict[str, bool]:
    alt = {}
    if auswahl_datei.exists():
        try:
            alt = json.loads(auswahl_datei.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            alt = {}
    ids = [r["id"] for r in catalog["releases"]]
    if schuetzen is not None:
        if schuetzen in ("all", "alle"):
            return {i: True for i in ids}
        if schuetzen in ("none", "keine"):
            return {i: False for i in ids}
        gewaehlt = {s.strip() for s in schuetzen.split(",") if s.strip()}
        unbekannt = gewaehlt - set(ids)
        if unbekannt:
            raise PaketFehler(t("Unbekannte Releases bei --protect: {}. Vorhanden: {}",
                                "Unknown releases for --protect: {}. Available: {}").format(
                ", ".join(sorted(unbekannt)), ", ".join(ids)))
        return {i: i in gewaehlt for i in ids}
    if not sys.stdin.isatty():
        print(t("Keine Rückfrage möglich: es gilt die letzte Auswahl, sonst „nicht schützen“.",
                "Cannot ask: using the last choice, otherwise \"don't protect\"."))
        return {i: bool(alt.get(i, False)) for i in ids}
    print(ERKLAERUNG[sprache.SPRACHE])
    return {r["id"]: frage_ja(t("Songs von „{}“ ({} Songs) schützen?", "Protect the songs of \"{}\" ({} songs)?")
                              .format(r["title"], len(r["tracks"])),
                              bool(alt.get(r["id"], False)))
            for r in catalog["releases"]}


def build_kopieren(build: Path, upload: Path) -> None:
    if upload.exists():
        shutil.rmtree(upload)
    shutil.copytree(build, upload, copy_function=verknuepfen, symlinks=False)


def geschuetzte_ordner(upload: Path, release: dict, base_url: str) -> set[Path]:
    """Album-Ordner plus die Ordner seiner Track-Seiten (Faircamp 2: <release>-<track>/)."""
    ordner = {(upload / release["id"]).resolve()}
    for t in release["tracks"]:
        ziel = ziel_aus_verweis(upload / "index.html", t["url"], upload, base_url)
        if ziel is not None:
            ordner.add(ziel)
    seite = upload / release["id"] / "index.html"
    if seite.exists():
        for href in TITEL_LINK.findall(seite.read_text(encoding="utf-8", errors="replace")):
            ziel = ziel_aus_verweis(seite, href, upload, base_url)
            if ziel is not None and ziel.parent == upload.resolve():
                ordner.add(ziel)
    return {o for o in ordner if o.is_dir() and o != upload.resolve()}


def offene_dateien_entfernen(ordner: set[Path]) -> int:
    weg = 0
    for o in ordner:
        for p in sorted(o.rglob("*"), reverse=True):
            if p.is_file() and p.suffix.lower() in OFFEN:
                p.unlink()
                weg += 1
            elif p.is_dir() and not any(p.iterdir()):
                p.rmdir()
    return weg


def seiten_umbauen(upload: Path, geschuetzt: dict[str, set[Path]], base_url: str, sonoverse_url: str,
                   artist: str, sprache: str) -> int:
    alle = set().union(*geschuetzt.values()) if geschuetzt else set()
    seite_zu_release = {o: rid for rid, ordner in geschuetzt.items() for o in ordner}
    knopf, satz = KNOPF.get(sprache[:2], KNOPF["en"])
    geaendert = 0
    for datei in upload.rglob("*.html"):
        text = datei.read_text(encoding="utf-8", errors="replace")
        neu = text

        def audio_weg(m):
            for treffer in VERWEIS.finditer(m.group(0)):
                ziel = ziel_aus_verweis(datei, treffer.group(1) or treffer.group(2), upload, base_url)
                if ziel is not None and any(innerhalb(ziel, o) for o in alle):
                    return ""
            return m.group(0)

        neu = AUDIO_BLOCK.sub(audio_weg, neu)
        rid = seite_zu_release.get(datei.parent.resolve())
        if rid and "sonoverse-hinweis" not in neu:
            link = f"{sonoverse_url.rstrip('/')}/k/{artist}/{rid}/"
            block = (f'<div class="sonoverse-hinweis"><p>{html.escape(satz)}</p>'
                     f'<a class="sonoverse-knopf" href="{html.escape(link)}">▶ {html.escape(knopf)}</a></div>')
            neu = neu.replace("</head>", STIL + "\n</head>", 1)
            neu = re.sub(r"<body\b([^>]*)>", lambda m: _klasse_dazu(m.group(0)), neu, count=1)
            knopf_html = (f'<a class="sonoverse-knopf" href="{html.escape(link)}" title="{html.escape(satz)}">'
                          f'▶ {html.escape(knopf)}</a>')
            if LISTEN_KNOPF.search(neu):
                # Faircamps „Listen“-Knopf oben wird zum Knopf zu Sonoverse
                neu = LISTEN_KNOPF.sub(lambda m: knopf_html, neu, count=1)
            elif '<div class="page_center">' in neu:
                neu = neu.replace('<div class="page_center">', '<div class="page_center">\n' + block, 1)
            else:
                neu = re.sub(r"(<body\b[^>]*>)", lambda m: m.group(1) + block, neu, count=1)
            neu = neu.replace('class="track streamable"', 'class="track"')
        if neu != text:
            neu_schreiben(datei, neu)
            geaendert += 1
    return geaendert


def _klasse_dazu(tag: str) -> str:
    if 'class="' in tag:
        return tag.replace('class="', 'class="sonoverse-geschuetzt ', 1)
    return tag[:-1] + ' class="sonoverse-geschuetzt">'


def pruefen_nichts_offen(upload: Path, alle: set[Path], base_url: str) -> list[str]:
    """Letzte Kontrolle: keine offene Audiodatei und kein Verweis auf eine in geschützten Ordnern."""
    fehler = []
    for o in alle:
        for p in o.rglob("*"):
            if p.is_file() and p.suffix.lower() in OFFEN:
                fehler.append(f"offene Datei: {p.relative_to(upload)}")
    for datei in upload.rglob("*"):
        if not datei.is_file() or datei.suffix.lower() not in TEXT or innerhalb(datei, upload / "sonoverse"):
            continue
        text = datei.read_text(encoding="utf-8", errors="replace")
        for treffer in VERWEIS.finditer(text):
            verweis = treffer.group(1) or treffer.group(2)
            if Path(unquote(urlsplit(verweis).path)).suffix.lower() not in OFFEN:
                continue
            ziel = ziel_aus_verweis(datei, verweis, upload, base_url)
            if ziel is not None and any(innerhalb(ziel, o) for o in alle):
                fehler.append(f"Verweis in {datei.relative_to(upload)}: {verweis}")
    return fehler


def schuetzen(catalog: dict, release: dict, info: dict, out: Path, stream_ziel: Path, vorschau: int,
              neue_schluessel: bool) -> int:
    from marktplatz_migrate import hls_verschluesselt, schluessel_fuer
    from versiegeln import versiegeln

    artist = catalog["artist"]["id"]
    key_basis = info["key_endpoint"].rstrip("/")
    neu = 0
    for t in release["tracks"]:
        sid = t["stream"]["id"]
        k, iv, erzeugt = schluessel_fuer(out / ".schluessel", sid, neue_schluessel)
        key_uri = f"{key_basis}/{artist}/{sid}"
        bauen = erzeugt or neue_schluessel
        dauer = t_("  (wird verschlüsselt, das dauert etwas)", "  (encrypting, this takes a while)") if bauen else ""
        print(f"  {sid}  {Path(t['_quelle']).name}{dauer}", flush=True)
        hls_verschluesselt(Path(t["_quelle"]), out / ".stream" / sid, k, iv, key_uri, vorschau, bauen)
        neu += bauen
        t["stream"]["encryption"] = {"method": "AES-128", "key_uri": key_uri,
                                     "sealed_key": versiegeln(k, info["enc_key"], aad=f"{artist}/{sid}")}
        if vorschau <= 0:
            t["preview"] = None
    quelle = out / ".stream" / release["id"]
    shutil.copytree(quelle, stream_ziel / release["id"], copy_function=verknuepfen, dirs_exist_ok=True)
    return neu


def cors_dateien(upload: Path, out: Path, origin: str) -> None:
    (upload / "sonoverse").mkdir(parents=True, exist_ok=True)
    (upload / "sonoverse" / ".htaccess").write_text(
        "# Sonoverse darf die geschützten Songs laden (CORS). Gilt nur für diesen Ordner.\n"
        "<IfModule mod_headers.c>\n"
        f'  Header set Access-Control-Allow-Origin "{origin}"\n'
        "</IfModule>\n", encoding="utf-8")
    (out / "CORS-SETTING.txt").write_text(
        "Protected songs need a permission from your web server (CORS) for the folder /sonoverse/.\n\n"
        "Apache (most web hosting plans): the file .htaccess in the folder upload/sonoverse/ takes care of it.\n"
        "It goes to the server along with everything else in the folder upload (show hidden files in\n"
        "your FTP program).\n\n"
        "Caddy (in the block of your site):\n"
        f'  header /sonoverse/* Access-Control-Allow-Origin "{origin}"\n\n'
        "nginx (in the server block of your site):\n"
        "  location /sonoverse/ {\n"
        f'      add_header Access-Control-Allow-Origin "{origin}" always;\n'
        "  }\n\n"
        "Then reload the web server. \"My Artist Studio\" shows whether it worked after \"Read now\".\n\n"
        f"Step-by-step help without technical knowledge: {origin}/en/help/permission/\n", encoding="utf-8")
    (out / "CORS-EINSTELLUNG.txt").write_text(
        "Geschützte Songs brauchen eine Freigabe des Webservers (CORS) für den Ordner /sonoverse/.\n\n"
        "Apache (die meisten Webspace-Angebote): Das erledigt die Datei .htaccess im Ordner upload/sonoverse/.\n"
        "Sie kommt mit auf den Server, wenn du alles hochlädst, was im Ordner upload liegt (versteckte\n"
        "Dateien im FTP-Programm einblenden).\n\n"
        "Caddy (im Block deiner Seite):\n"
        f'  header /sonoverse/* Access-Control-Allow-Origin "{origin}"\n\n'
        "nginx (im server-Block deiner Seite):\n"
        "  location /sonoverse/ {\n"
        f'      add_header Access-Control-Allow-Origin "{origin}" always;\n'
        "  }\n\n"
        "Danach den Webserver neu laden. Ob es geklappt hat, zeigt \"Mein Artist Studio\" nach \"Jetzt einlesen\".\n\n"
        f"Ausführliche Hilfe ohne Technikwissen: {origin}/de/hilfe/freigabe/\n", encoding="utf-8")


def _sprache_vorab(argv) -> str | None:
    """--lang muss vor dem Aufbau der Hilfe feststehen."""
    argv = list(sys.argv[1:] if argv is None else argv)
    for i, a in enumerate(argv):
        for name in ("--lang", "--sprache"):
            if a == name and i + 1 < len(argv):
                return argv[i + 1]
            if a.startswith(name + "="):
                return a.split("=", 1)[1]
    return None


def main(argv=None) -> int:
    sprache.setzen(_sprache_vorab(argv))
    ap = argparse.ArgumentParser(
        prog="sonoverse-prepare", formatter_class=argparse.RawDescriptionHelpFormatter,
        description=t("Bereitet eine fertig gebaute Faircamp-Seite für Sonoverse vor und lädt sie auf Wunsch hoch.",
                      "Prepares a finished Faircamp build for Sonoverse and uploads it if you like.")
        + ERKLAERUNG[sprache.SPRACHE],
        epilog=t("Deutsche Optionsnamen (--katalog, --schuetzen, --hochladen …) gehen weiterhin.",
                 "German option names (--katalog, --schuetzen, --hochladen …) still work."))
    ap.add_argument("--lang", "--sprache", choices=["en", "de"],
                    help=t("Sprache (Standard: Systemsprache, sonst Englisch)", "language (default: system language, else English)"))
    ap.add_argument("--site", type=Path, help=t("Faircamp-Ordner mit site.eno (wird nur gelesen)",
                                                "Faircamp folder with site.eno (read only)"))
    ap.add_argument("--build", type=Path, help=t("fertiger Faircamp-Build (wird nur gelesen)",
                                                 "finished Faircamp build (read only)"))
    ap.add_argument("--extra", type=Path, help=t("sonoverse.eno (Standard: <site>/sonoverse.eno)",
                                                 "sonoverse.eno (default: <site>/sonoverse.eno)"))
    ap.add_argument("--catalog", "--katalog", dest="katalog", metavar="URL", default="https://sonoverse.org",
                    help=t("Adresse von Sonoverse", "address of Sonoverse"))
    ap.add_argument("--out", type=Path, default=Path("sonoverse-paket"),
                    help=t("Ergebnisordner", "output folder"))
    ap.add_argument("--protect", "--schuetzen", dest="schuetzen", metavar="RELEASES",
                    help=t("ohne Rückfrage: none | all | <release>,<release>",
                           "without asking: none | all | <release>,<release>"))
    ap.add_argument("--new-keys", "--neue-schluessel", dest="neue_schluessel", action="store_true",
                    help=t("Schlüssel geschützter Songs wechseln", "change the keys of protected songs"))
    ap.add_argument("--upload", "--hochladen", dest="hochladen", action="store_true",
                    help=t("danach ohne Rückfrage zum Hochladen übergehen", "go on to upload without asking"))
    ap.add_argument("--upload-only", "--nur-hochladen", dest="nur_hochladen", action="store_true",
                    help=t("vorhandenes Paket in --out nur hochladen", "only upload the existing package in --out"))
    ap.add_argument("--address", "--adresse", dest="adresse", metavar="URL",
                    help=t("nur für lokale Tests: Adresse, unter der das Paket erreichbar ist (z. B. http://localhost:8510)",
                           "local tests only: address where the package is served (e.g. http://localhost:8510)"))
    args = ap.parse_args(argv)
    if not args.nur_hochladen and not (args.site and args.build):
        ap.error(t("--site und --build sind nötig (außer bei --upload-only)",
                   "--site and --build are required (except with --upload-only)"))
    if args.nur_hochladen:
        return hochladen_starten(args.out.expanduser().resolve(), args.katalog)

    site, build = args.site.expanduser().resolve(), args.build.expanduser().resolve()
    out = args.out.expanduser().resolve()
    try:
        if not (build / "index.html").exists():
            raise PaketFehler(t("{} ist kein fertiger Faircamp-Build (index.html fehlt)",
                                "{} is not a finished Faircamp build (index.html missing)").format(build))
        if innerhalb(out, build) or innerhalb(build, out) or innerhalb(out, site) or innerhalb(site, out):
            raise PaketFehler(t("--out darf nicht in --site oder --build liegen und sie nicht enthalten",
                                "--out must not be inside --site or --build, nor contain them"))
        extra_pfad = args.extra.expanduser() if args.extra else eno.sonoverse_eno(site)
        if not extra_pfad.exists():
            raise PaketFehler(t("{} fehlt (artist_id und Eigentumscode von Sonoverse)",
                                "{} is missing (artist_id and ownership code from Sonoverse)").format(extra_pfad))
        extra = eno.load(extra_pfad)
        vorschau = int(extra.get("preview_seconds", "60"))
        seiten_sprache = str(eno.load(site / "site.eno").get("language", "en"))
        catalog = build_catalog(site, extra_pfad, build, stream_base="/sonoverse/stream/")
        out.mkdir(parents=True, exist_ok=True)
        wahl = releases_waehlen(catalog, out / "auswahl.json", args.schuetzen)
        (out / "auswahl.json").write_text(json.dumps(wahl, indent=2) + "\n", encoding="utf-8")

        info = None
        if any(wahl.values()):
            from marktplatz_migrate import katalog_info
            info = katalog_info(args.katalog)

        print(t("\nKopiere den Build nach {} …", "\nCopying the build to {} …").format(out / "upload"), flush=True)
        upload = out / "upload"
        build_kopieren(build, upload)
        base_url = catalog["portal"]["base_url"]
        artist = catalog["artist"]["id"]
        catalog.update(version=FORMAT_VERSION, generator=GENERATOR)
        catalog["portal"].pop("access_endpoint", None)
        catalog["portal"]["catalog_url"] = base_url.rstrip("/") + "/sonoverse.json"

        geschuetzt: dict[str, set[Path]] = {}
        neu = weg = 0
        for r in catalog["releases"]:
            if wahl.get(r["id"]):
                print(t("Schütze {}:", "Protecting {}:").format(r["title"]), flush=True)
                geschuetzt[r["id"]] = geschuetzte_ordner(upload, r, base_url)
                neu += schuetzen(catalog, r, info, out, upload / "sonoverse" / "stream", vorschau,
                                 args.neue_schluessel)
                r["mode"] = "preview"
                r["playback"] = "encrypted"
            else:
                # Sonoverse spielt die Dateien der Faircamp-Seite direkt; die Vorschau schneidet der Player
                r["mode"] = "free"
                r["playback"] = "direct"
                for trk in r["tracks"]:
                    trk.pop("stream", None)
                    trk["preview"] = ({"seconds": min(vorschau, int(trk["duration_seconds"]))}
                                      if vorschau > 0 else None)
        if geschuetzt:
            weg = offene_dateien_entfernen(set().union(*geschuetzt.values()))
            seiten = seiten_umbauen(upload, geschuetzt, base_url, args.katalog, artist, seiten_sprache)
            cors_dateien(upload, out, urlsplit(args.katalog)._replace(path="").geturl().rstrip("/"))
            fehler = pruefen_nichts_offen(upload, set().union(*geschuetzt.values()), base_url)
            if fehler:
                raise PaketFehler(t("Im Upload-Paket ist noch Offenes:", "The upload package still contains open files:")
                                  + "\n  " + "\n  ".join(fehler[:20]))
        else:
            seiten = 0
        text = json.dumps(ohne_intern(catalog), ensure_ascii=False, indent=2) + "\n"
        if args.adresse:
            # Lokaler Test (Ben, 27.12.2026): alle Adressen im Katalog auf den Testserver umbiegen. Die
            # Seiten selbst verweisen relativ, die bleiben, wie sie sind.
            alt, test = base_url.rstrip("/"), args.adresse.rstrip("/")
            text = text.replace(json.dumps(alt)[:-1], json.dumps(test)[:-1])
        (upload / "sonoverse.json").write_text(text, encoding="utf-8")
        # fürs Hochladen: in diesen Ordnern muss alles weg, was es im Paket nicht mehr gibt (Ben, 27.12.2026)
        ordner = sorted({p.relative_to(upload).as_posix() for s in geschuetzt.values() for p in s})
        (out / "geschuetzt.json").write_text(json.dumps({"katalog": args.katalog, "ordner": ordner}, indent=2)
                                             + "\n", encoding="utf-8")
    except (PaketFehler, GeneratorError, eno.EnoError, OSError, ValueError) as exc:
        print(t("\nFehler: {}", "\nError: {}").format(exc), file=sys.stderr)
        return 1

    n = sum(len(r["tracks"]) for r in catalog["releases"])
    geschuetzte_songs = sum(len(r["tracks"]) for r in catalog["releases"] if wahl.get(r["id"]))
    print(t("\nFertig: {} Releases, {} Songs, davon {} geschützt.", "\nDone: {} releases, {} songs, {} of them protected.")
          .format(len(catalog["releases"]), n, geschuetzte_songs))
    if geschuetzt:
        print(t("  {} offene Dateien aus geschützten Releases entfernt, {} Seiten angepasst, {} Songs neu verschlüsselt.",
                "  {} open files removed from protected releases, {} pages changed, {} songs newly encrypted.")
              .format(weg, seiten, neu))
        print(t("  Webserver-Freigabe (CORS): siehe {}", "  Web server permission (CORS): see {}")
              .format(out / t("CORS-EINSTELLUNG.txt", "CORS-SETTING.txt")))
    print(t("\nDeine fertige Seite liegt im Ordner {}/. Sie kommt statt des Faircamp-Builds auf deinen Server.",
            "\nYour finished site is in the folder {}/. It goes to your server instead of the Faircamp build.")
          .format(upload))
    print(t("Nicht hochladen: {} (gut aufheben) und {}.", "Do not upload: {} (keep it safe) and {}.")
          .format(out / ".schluessel", out / ".stream"))
    print(t("Nach jedem Faircamp-Neubau dieses Werkzeug erneut ausführen und wieder hochladen.",
            "Run this tool again after every Faircamp rebuild and upload again."))
    if args.hochladen or (sys.stdin.isatty() and hochladen.ja(t("\nJetzt auf deinen Server hochladen?",
                                                                 "\nUpload to your server now?"))):
        return hochladen_starten(out, args.katalog)
    return 0


def hochladen_starten(out: Path, katalog: str) -> int:
    datei = out / "geschuetzt.json"
    if not (out / "upload" / "sonoverse.json").exists() or not datei.exists():
        print(t("\nFehler: In {} liegt kein fertiges Paket. Erst ohne --upload-only erzeugen.",
                "\nError: there is no finished package in {}. Create it first without --upload-only.").format(out),
              file=sys.stderr)
        return 1
    daten = json.loads(datei.read_text(encoding="utf-8"))
    try:
        hochladen.hochladen(out, daten["katalog"], daten["ordner"])
    except hochladen.HochladenFehler as exc:
        print(t("\nFehler: {}", "\nError: {}").format(exc), file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print(t("\nAbgebrochen.", "\nCancelled."), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
