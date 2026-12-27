#!/usr/bin/env python3
"""marktplatz-migrate: macht eine Faircamp-2-Seite marktplatzfähig (Modell 2, selbst gehostet).

Erzeugt im Ausgabeordner einen Unterordner webroot/. Dessen Inhalt kommt unverändert in das
Wurzelverzeichnis der Faircamp-Seite auf dem eigenen Webserver (Ben, 28.11.2026):

  webroot/sonoverse.json                               Katalogdatei (Format marktplatz-catalog v2)
  webroot/sonoverse/stream/<release>/<NN>/index.m3u8   voller Track, HLS mit AES-128 verschlüsselt
  webroot/sonoverse/stream/<release>/<NN>/seg_*.ts
  webroot/sonoverse/stream/<release>/<NN>/preview.mp3  freie Vorschau (unverschlüsselt)

Früher lag alles unter /marktplatz/ (catalog.json und stream/). Die Zentrale liest im Übergang
weiter /marktplatz/catalog.json, solange es noch keine /sonoverse.json gibt.

Die Track-Schlüssel stehen nur versiegelt (mit dem öffentlichen Schlüssel der Zentrale) in der
catalog.json. Die Zentrale gibt sie nur an Hörer mit gültigem Abo heraus. Auf dem Webserver des
Künstlers ist dafür kein Zusatzprogramm nötig, nur statische Dateien und eine CORS-Freigabe.

Lokale Kopien der Track-Schlüssel landen in <ausgabe>/.schluessel/ (NICHT hochladen). Sie
erlauben erneute Läufe ohne Neuverschlüsselung; --neue-schluessel wechselt alle Schlüssel.

Modus (sonoverse.eno "mode", pro Release als Abschnitt überschreibbar, oder --modus):
  frei      Standard. Die Faircamp-Seite bleibt, wie sie ist (volle Tracks frei).
  vorschau  Zusätzlich wird unter <ausgabe>/seite-vorschau/build eine Faircamp-Seite gebaut,
            die nur Vorschauen enthält. Die muss dann statt der normalen Seite deployt werden.

Liest den Faircamp-Ordner und den Build nur. Lädt nichts hoch.

Beispiel:
  python3 generator/marktplatz_migrate.py --site ~/faircamp/my-site \
      --build ~/faircamp/build --extra example/sonoverse.eno \
      --out ~/sonoverse-package
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eno  # noqa: E402
from faircamp2catalog import GeneratorError, build_catalog, ohne_intern  # noqa: E402
from versiegeln import versiegeln  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FORMAT_VERSION = 2


def katalog_info(url: str) -> dict:
    with urllib.request.urlopen(url.rstrip("/") + "/.well-known/marktplatz.json", timeout=10) as r:
        info = json.load(r)
    if "enc_key" not in info or "key_endpoint" not in info:
        raise GeneratorError("Die Zentrale liefert keinen Verschlüsselungsschlüssel")
    return info


def hls_verschluesselt(audio: Path, ziel: Path, schluessel: bytes, iv: bytes, key_uri: str,
                       vorschau: int, neu: bool) -> None:
    ziel.mkdir(parents=True, exist_ok=True)
    playlist = ziel / "index.m3u8"
    if neu or not playlist.exists():
        for alt in ziel.glob("seg_*.ts"):
            alt.unlink()
        tmp = ziel / ".hls.key"
        info = ziel / ".hls.keyinfo"
        tmp.write_bytes(schluessel)
        info.write_text(f"{key_uri}\n{tmp}\n{iv.hex()}\n")
        try:
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(audio), "-vn", "-map", "0:a:0",
                "-c:a", "aac", "-b:a", "128k", "-ac", "2",
                "-f", "hls", "-hls_time", "6", "-hls_playlist_type", "vod",
                "-hls_key_info_file", str(info),
                "-hls_segment_filename", str(ziel / "seg_%05d.ts"), str(playlist),
            ], check=True)
        finally:
            tmp.unlink(missing_ok=True)
            info.unlink(missing_ok=True)
    if vorschau > 0 and (neu or not (ziel / "preview.mp3").exists()):
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(audio), "-vn", "-t", str(vorschau),
            "-af", f"afade=t=out:st={max(vorschau - 3, 0)}:d=3",
            "-c:a", "libmp3lame", "-q:a", "5", str(ziel / "preview.mp3"),
        ], check=True)


def schluessel_fuer(ablage: Path, sid: str, neu: bool) -> tuple[bytes, bytes, bool]:
    """Liefert (Schlüssel, IV, neu_erzeugt). Wiederverwendet vorhandene, außer bei --neue-schluessel."""
    datei = ablage / (sid.replace("/", "_") + ".json")
    if datei.exists() and not neu:
        d = json.loads(datei.read_text())
        return bytes.fromhex(d["key"]), bytes.fromhex(d["iv"]), False
    k, iv = secrets.token_bytes(16), secrets.token_bytes(16)
    ablage.mkdir(parents=True, exist_ok=True, mode=0o700)
    datei.touch(mode=0o600)
    datei.write_text(json.dumps({"key": k.hex(), "iv": iv.hex()}))
    return k, iv, True


def vorschau_seite(site: Path, ziel: Path, sekunden: int) -> None:
    env = {**os.environ, "ZIEL": str(ziel.resolve())}
    subprocess.run([str(REPO / "scripts" / "faircamp-vorschau-bauen.sh"), str(site), str(sekunden)],
                   check=True, env=env)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True, type=Path, help="Faircamp-2-Ordner (wird nur gelesen)")
    ap.add_argument("--build", type=Path, help="fertiger Faircamp-Build (wird nur gelesen)")
    ap.add_argument("--extra", type=Path, help="sonoverse.eno (Standard: <site>/sonoverse.eno, sonst die alte marktplatz.eno)")
    ap.add_argument("--katalog", required=True, help="Adresse der Zentrale, z.B. https://katalog.example")
    ap.add_argument("--out", type=Path, default=Path("marktplatz-ausgabe"))
    ap.add_argument("--modus", choices=["frei", "vorschau"], help="überschreibt mode aus sonoverse.eno")
    ap.add_argument("--neue-schluessel", action="store_true", help="alle Track-Schlüssel wechseln")
    ap.add_argument("--alter-pfad", action="store_true",
                    help="alte Ablage /marktplatz/catalog.json + /marktplatz/stream/ (für schon hochgeladene Songs)")
    args = ap.parse_args(argv)

    site = args.site.expanduser()
    extra_pfad = args.extra or eno.sonoverse_eno(site)
    extra = eno.load(extra_pfad)
    vorschau = int(extra.get("preview_seconds", "60"))
    try:
        info = katalog_info(args.katalog)
        catalog = build_catalog(site, extra_pfad, args.build.expanduser() if args.build else None,
                                stream_base="/marktplatz/stream/" if args.alter_pfad else "/sonoverse/stream/")
    except (GeneratorError, OSError, ValueError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1

    webroot = args.out / "webroot"
    mp = args.out / "marktplatz" if args.alter_pfad else webroot / "sonoverse"
    katalog_datei = mp / "catalog.json" if args.alter_pfad else webroot / "sonoverse.json"
    ablage = args.out / ".schluessel"
    key_basis = info["key_endpoint"].rstrip("/")
    artist = catalog["artist"]["id"]
    catalog["version"] = FORMAT_VERSION
    catalog["generator"] = "marktplatz-migrate 0.1"
    catalog["portal"].pop("access_endpoint", None)
    catalog["portal"]["catalog_url"] = catalog["portal"]["base_url"].rstrip("/") + (
        "/marktplatz/catalog.json" if args.alter_pfad else "/sonoverse.json")
    if args.modus:
        for r in catalog["releases"]:
            r["mode"] = "preview" if args.modus == "vorschau" else "free"

    neue = 0
    for r in catalog["releases"]:
        for t in r["tracks"]:
            sid = t["stream"]["id"]
            k, iv, erzeugt = schluessel_fuer(ablage, sid, args.neue_schluessel)
            key_uri = f"{key_basis}/{artist}/{sid}"
            neu_bauen = erzeugt or args.neue_schluessel
            print(f"{sid}  {Path(t['_quelle']).name}{'  (neu)' if neu_bauen else ''}", flush=True)
            hls_verschluesselt(Path(t["_quelle"]), mp / "stream" / sid, k, iv, key_uri, vorschau, neu_bauen)
            neue += neu_bauen
            t["stream"]["encryption"] = {
                "method": "AES-128", "key_uri": key_uri,
                "sealed_key": versiegeln(k, info["enc_key"], aad=f"{artist}/{sid}"),
            }
            if vorschau <= 0:
                t["preview"] = None

    mp.mkdir(parents=True, exist_ok=True)
    katalog_datei.write_text(json.dumps(ohne_intern(catalog), ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    if any(r["mode"] == "preview" for r in catalog["releases"]):
        vorschau_seite(site, args.out / "seite-vorschau", vorschau)

    n = sum(len(r["tracks"]) for r in catalog["releases"])
    print(f"\nFertig: {katalog_datei}, {len(catalog['releases'])} Releases, {n} Tracks, {neue} neu verschlüsselt.")
    print(f"Hochladen: den Inhalt von {webroot}/ ins Wurzelverzeichnis der Seite (nicht {ablage}/).")
    print("Beim normalen Faircamp-Deploy mit rsync --delete künftig --exclude /sonoverse/ "
          "--exclude /sonoverse.json angeben.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
