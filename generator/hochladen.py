"""Hochladen des fertigen Pakets auf den Server des Künstlers (Ben, 27.12.2026).

Zwei Wege, beide ohne Zusatzpakete:
  ssh    über rsync und SSH (eigener Server oder Webspace mit SSH-Zugang). Das Passwort oder den Schlüssel
         fragt ssh selbst ab, das Werkzeug sieht es nie.
  ftps   FTP mit Verschlüsselung (TLS), wie es fast jeder Webspace anbietet. Das Passwort wird nur
         abgefragt, nie gespeichert, nie angezeigt und nie auf der Kommandozeile übergeben.
Unverschlüsseltes FTP gibt es nicht: Passwort und Dateien gingen sonst lesbar durchs Netz.

Ablauf: Verbindung erfragen (Vorschläge aus dem letzten Lauf), Plan zeigen, erst nach einem Ja handeln.
  - neue und geänderte Dateien werden hochgeladen
  - Dateien in geschützten Release-Ordnern, die es im Paket nicht mehr gibt (die alten offenen Songs),
    werden gelöscht. Sonst wäre der Schutz wirkungslos.
  - alle anderen Dateien, die nur auf dem Server liegen, bleiben, außer du sagst ausdrücklich ja
Gespeichert wird in <out>/verbindung.json nur Weg, Server, Port, Benutzer und Ordner.
"""
from __future__ import annotations

import ftplib
import getpass
import hashlib
import ipaddress
import json
import os
import posixpath
import shutil
import socket
import ssl
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import sprache
from sprache import t


class HochladenFehler(Exception):
    pass


@dataclass
class Verbindung:
    weg: str = "ftps"          # ftps | ssh
    server: str = ""
    port: int = 0
    benutzer: str = ""
    ordner: str = ""           # Ordner der Seite auf dem Server, z. B. /music oder /var/www/music
    ssh_schluessel: str = ""   # optional, Pfad zum privaten Schlüssel
    ssh_known_hosts: str = ""  # optional, eigene known_hosts-Datei (Tests)
    tls_ca: str = ""           # optional, nur für Testserver mit eigenem Zertifikat

    def standard_port(self) -> int:
        return self.port or (22 if self.weg == "ssh" else 21)


@dataclass
class Plan:
    hoch: list[str] = field(default_factory=list)        # neu oder geändert
    neu: int = 0
    pflicht_weg: list[str] = field(default_factory=list)  # nur auf dem Server, in geschützten Ordnern
    fremd: list[str] = field(default_factory=list)        # nur auf dem Server, sonst wo


# ---------------------------------------------------------------- Schutz vor Versehen

def _lokal(host: str) -> bool:
    host = (host or "").strip("[]").lower()
    if host in ("localhost", "") or host.endswith((".localhost", ".test")):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def ziel_pruefen(v: Verbindung, katalog: str) -> None:
    """Ein Paket für einen lokalen Test-Katalog gehört nie auf einen echten Server."""
    if _lokal(urlsplit(katalog).hostname or "") and not _lokal(v.server):
        raise HochladenFehler(t(
            "Dieses Paket ist mit dem lokalen Katalog {} verknüpft und darf nur auf einen lokalen Testserver. "
            "Für deinen echten Server das Paket ohne --catalog neu erzeugen.",
            "This package is linked to the local catalog {} and may only go to a local test server. "
            "For your real server, create the package again without --catalog.").format(katalog))


# ---------------------------------------------------------------- Abfrage

def _frage(text: str, vorschlag: str = "") -> str:
    zusatz = f" [{vorschlag}]" if vorschlag else ""
    antwort = input(f"{text}{zusatz}: ").strip()
    return antwort or vorschlag


def ja(text: str, standard: bool = False) -> bool:
    antwort = input(f"{text} {sprache.jn(standard)} ").strip().lower()
    return standard if not antwort else antwort in sprache.JA


def verbindung_erfragen(datei: Path, vorgabe: dict | None = None) -> Verbindung:
    alt = Verbindung(**json.loads(datei.read_text(encoding="utf-8"))) if datei.exists() else Verbindung()
    for k, wert in (vorgabe or {}).items():
        if wert:
            setattr(alt, k, wert)
    print(t("\nWohin soll die Seite? Die Angaben findest du im Kundenmenü deines Anbieters.",
            "\nWhere should the site go? You will find the details in your provider's customer menu."))
    print(t("  ftps = FTP mit Verschlüsselung (fast jeder Webspace)",
            "  ftps = FTP with encryption (almost every web hosting plan)"))
    print(t("  ssh  = eigener Server oder Webspace mit SSH-Zugang (braucht rsync auf dem Server)",
            "  ssh  = your own server or hosting with SSH access (needs rsync on the server)"))
    weg = ""
    while weg not in ("ftps", "ssh"):
        weg = _frage(t("Weg (ftps oder ssh)", "Method (ftps or ssh)"), alt.weg).lower()
    v = Verbindung(weg=weg, ssh_schluessel=alt.ssh_schluessel, ssh_known_hosts=alt.ssh_known_hosts, tls_ca=alt.tls_ca)
    v.server = _frage(t("Server (z. B. ftp.example.com)", "Server (e.g. ftp.example.com)"), alt.server)
    port = _frage("Port", str(alt.port or (22 if weg == "ssh" else 21)))
    v.port = int(port) if port.isdigit() else 0
    v.benutzer = _frage(t("Benutzername", "User name"), alt.benutzer)
    v.ordner = _frage(t("Ordner deiner Seite auf dem Server (dort, wo bisher deine Faircamp-Seite liegt)",
                        "Folder of your site on the server (where your Faircamp site has been until now)"),
                      alt.ordner or "/")
    if not (v.server and v.benutzer):
        raise HochladenFehler(t("Server und Benutzername sind nötig.", "Server and user name are required."))
    return v


# ---------------------------------------------------------------- lokale Dateien

def lokale_dateien(upload: Path) -> dict[str, Path]:
    return {p.relative_to(upload).as_posix(): p for p in sorted(upload.rglob("*")) if p.is_file()}


def _pruefsumme(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for stueck in iter(lambda: f.read(1 << 20), b""):
            h.update(stueck)
    return h.hexdigest()


def _in(pfad: str, ordner: list[str]) -> bool:
    return any(pfad == o or pfad.startswith(o.rstrip("/") + "/") for o in ordner)


def _einordnen(plan: Plan, nur_server: list[str], geschuetzt: list[str]) -> Plan:
    for p in sorted(nur_server):
        (plan.pflicht_weg if _in(p.rstrip("/"), geschuetzt) else plan.fremd).append(p)
    return plan


# ---------------------------------------------------------------- SSH mit rsync

def _ssh_befehl(v: Verbindung) -> str:
    # beim ersten Mal den Server merken statt nachzufragen, danach warnt ssh bei jeder Änderung
    teile = ["ssh", "-p", str(v.standard_port()), "-o", "StrictHostKeyChecking=accept-new"]
    if v.ssh_known_hosts:
        teile += ["-o", f"UserKnownHostsFile={Path(v.ssh_known_hosts).expanduser()}"]
    if v.ssh_schluessel:
        teile += ["-i", str(Path(v.ssh_schluessel).expanduser()), "-o", "IdentitiesOnly=yes"]
    return " ".join(teile)


def _rsync(v: Verbindung, upload: Path, *extra: str) -> subprocess.CompletedProcess:
    if not shutil.which("rsync"):
        raise HochladenFehler(t("rsync fehlt auf deinem Rechner (Linux: sudo apt install rsync).",
                                "rsync is missing on your computer (Linux: sudo apt install rsync)."))
    ziel = f"{v.benutzer}@{v.server}:{v.ordner.rstrip('/') or '/'}/"
    befehl = ["rsync", "-rlt", "--chmod=D755,F644", "-e", _ssh_befehl(v), *extra, f"{upload}/", ziel]
    return subprocess.run(befehl, text=True, capture_output="--dry-run" in extra)


def ssh_plan(v: Verbindung, upload: Path, geschuetzt: list[str]) -> Plan:
    erg = _rsync(v, upload, "--dry-run", "--itemize-changes", "--delete")
    if erg.returncode != 0:
        raise HochladenFehler(t("Verbindung über SSH fehlgeschlagen:", "SSH connection failed:")
                              + "\n" + erg.stderr.strip()[-800:])
    plan, nur_server = Plan(), []
    for zeile in erg.stdout.splitlines():
        if zeile.startswith("*deleting "):
            nur_server.append(zeile[len("*deleting "):].strip())
        elif zeile[:2] in ("<f", ">f"):
            pfad = zeile[12:].strip() if zeile[11:12] == " " else zeile.split(" ", 1)[1].strip()
            plan.hoch.append(pfad)
            plan.neu += "+++++++" in zeile[2:11]
    return _einordnen(plan, nur_server, geschuetzt)


def _filter_muster(pfad: str) -> str:
    for z in "\\*?[":
        pfad = pfad.replace(z, "\\" + z)
    return "/" + (pfad.rstrip("/") + "/***" if pfad.endswith("/") else pfad)


def ssh_ausfuehren(v: Verbindung, upload: Path, plan: Plan, fremd_loeschen: bool) -> None:
    behalten = [] if fremd_loeschen else plan.fremd
    with tempfile.NamedTemporaryFile("w", suffix=".filter", delete=False, encoding="utf-8") as f:
        for p in behalten:
            f.write(f"P {_filter_muster(p)}\n")
    try:
        erg = _rsync(v, upload, "--delete", f"--filter=merge {f.name}", "--info=progress2")
    finally:
        os.unlink(f.name)
    if erg.returncode != 0:
        raise HochladenFehler(t("Hochladen über SSH ist nicht vollständig gelungen (siehe Meldung oben). "
                                "Einfach noch einmal starten, es geht dort weiter.",
                                "Uploading via SSH did not complete (see message above). "
                                "Just start again, it continues where it stopped."))


# ---------------------------------------------------------------- FTP mit TLS

class _FTP(ftplib.FTP_TLS):
    """Datenverbindung im passiven Modus auf die Adresse der Steuerverbindung (hinter NAT üblich)."""

    def makepasv(self):
        _, port = super().makepasv()
        return self.sock.getpeername()[0], port


def ftps_verbinden(v: Verbindung, passwort: str) -> ftplib.FTP_TLS:
    ctx = ssl.create_default_context(cafile=str(Path(v.tls_ca).expanduser()) if v.tls_ca else None)
    ftp = _FTP(context=ctx, timeout=30)
    try:
        ftp.connect(v.server, v.standard_port())
        ftp.login(v.benutzer, passwort)
        ftp.prot_p()  # auch die Dateien verschlüsselt übertragen
        ftp.cwd(v.ordner or "/")
    except ssl.SSLError as e:
        raise HochladenFehler(t("Verschlüsselte Verbindung nicht möglich ({}). Bietet dein Anbieter "
                                "„FTP mit TLS“ oder „FTPS“ an?",
                                "Encrypted connection not possible ({}). Does your provider offer "
                                "\"FTP with TLS\" or \"FTPS\"?").format(e.reason)) from e
    except ftplib.error_perm as e:
        raise HochladenFehler(t("Anmeldung oder Ordner abgelehnt: {}", "Login or folder refused: {}").format(e)) from e
    except (OSError, ftplib.Error) as e:
        raise HochladenFehler(t("Keine Verbindung zu {}: {}", "No connection to {}: {}").format(v.server, e)) from e
    return ftp


def _ftp_liste(ftp: ftplib.FTP, ordner: str) -> list[tuple[str, bool, int]]:
    """(Name, ist Ordner, Größe). Erst MLSD, sonst LIST im Unix-Format."""
    try:
        return [(n, f.get("type") == "dir", int(f.get("size", 0) or 0))
                for n, f in ftp.mlsd(ordner, ["type", "size"]) if f.get("type") in ("dir", "file")]
    except ftplib.error_perm:
        pass
    zeilen: list[str] = []
    ftp.retrlines(f"LIST -a {ordner}" if ordner else "LIST -a", zeilen.append)
    eintraege = []
    for z in zeilen:
        teile = z.split(None, 8)
        if len(teile) < 9 or teile[8] in (".", ".."):
            continue
        name = teile[8].split(" -> ")[0]
        eintraege.append((name, z.startswith("d"), int(teile[4]) if teile[4].isdigit() else -1))
    return eintraege


def ftp_bestand(ftp: ftplib.FTP) -> tuple[dict[str, int], set[str]]:
    """Alle Dateien (mit Größe) und Ordner unterhalb des aktuellen Ordners."""
    dateien, ordner, offen = {}, set(), [""]
    while offen:
        o = offen.pop()
        for name, ist_ordner, groesse in _ftp_liste(ftp, o):
            pfad = posixpath.join(o, name) if o else name
            if ist_ordner:
                ordner.add(pfad)
                offen.append(pfad)
            else:
                dateien[pfad] = groesse
    return dateien, ordner


def ftps_plan(ftp: ftplib.FTP, upload: Path, geschuetzt: list[str], merker: Path) -> tuple[Plan, dict]:
    lokal = lokale_dateien(upload)
    entfernt, _ = ftp_bestand(ftp)
    zuletzt = json.loads(merker.read_text(encoding="utf-8")) if merker.exists() else {}
    summen = {pfad: _pruefsumme(p) for pfad, p in lokal.items()}
    plan = Plan()
    for pfad, p in lokal.items():
        da = pfad in entfernt
        if not da or entfernt[pfad] != p.stat().st_size or zuletzt.get(pfad) != summen[pfad]:
            plan.hoch.append(pfad)
            plan.neu += not da
    return _einordnen(plan, [p for p in entfernt if p not in lokal], geschuetzt), summen


def ftps_ausfuehren(ftp: ftplib.FTP, upload: Path, plan: Plan, fremd_loeschen: bool,
                    summen: dict, merker: Path) -> None:
    angelegt: set[str] = set()
    zuletzt = json.loads(merker.read_text(encoding="utf-8")) if merker.exists() else {}
    for i, pfad in enumerate(plan.hoch, 1):
        teile = pfad.split("/")[:-1]
        for n in range(1, len(teile) + 1):
            o = "/".join(teile[:n])
            if o not in angelegt:
                try:
                    ftp.mkd(o)
                except ftplib.error_perm:
                    pass  # gibt es schon
                angelegt.add(o)
        with (upload / pfad).open("rb") as f:
            ftp.storbinary(f"STOR {pfad}", f)
        zuletzt[pfad] = summen[pfad]
        if i % 25 == 0 or i == len(plan.hoch):
            print(t("  {}/{} hochgeladen", "  {}/{} uploaded").format(i, len(plan.hoch)), flush=True)
            merker.write_text(json.dumps(zuletzt, indent=0), encoding="utf-8")
    weg = plan.pflicht_weg + (plan.fremd if fremd_loeschen else [])
    for pfad in weg:
        ftp.delete(pfad)
        zuletzt.pop(pfad, None)
    # leere Ordner in geschützten Releases aufräumen (tiefste zuerst)
    for o in sorted({posixpath.dirname(p) for p in plan.pflicht_weg}, key=lambda s: -s.count("/")):
        while o:
            try:
                ftp.rmd(o)
            except ftplib.error_perm:
                break
            o = posixpath.dirname(o)
    merker.write_text(json.dumps(zuletzt, indent=0), encoding="utf-8")


# ---------------------------------------------------------------- Ablauf

def _zeigen(titel: str, liste: list[str], max_zeilen: int = 15) -> None:
    print(f"\n{titel}: {len(liste)}")
    for p in liste[:max_zeilen]:
        print(f"    {p}")
    if len(liste) > max_zeilen:
        print(t("    … und {} weitere", "    … and {} more").format(len(liste) - max_zeilen))


def plan_zeigen(plan: Plan) -> None:
    print(t("\nNeu oder geändert, wird hochgeladen: {} (davon {} neu)",
            "\nNew or changed, will be uploaded: {} ({} of them new)").format(len(plan.hoch), plan.neu))
    if plan.pflicht_weg:
        _zeigen(t("Wird gelöscht, alte offene Dateien geschützter Releases (nötig für den Schutz)",
                  "Will be deleted, old open files of protected releases (needed for the protection)"),
                plan.pflicht_weg)
    if plan.fremd:
        _zeigen(t("Liegt nur auf dem Server und gehört nicht zum Paket (bleibt, wenn du nicht ja sagst)",
                  "Only on the server and not part of the package (stays unless you say yes)"),
                plan.fremd)


def hochladen(out: Path, katalog: str, geschuetzt: list[str], vorgabe: dict | None = None) -> bool:
    """Fragt alles ab, zeigt den Plan und lädt nach einem Ja hoch. False, wenn nichts passiert ist."""
    upload = out / "upload"
    v = verbindung_erfragen(out / "verbindung.json", vorgabe)
    ziel_pruefen(v, katalog)
    # erst nach der Prüfung merken, nie das Passwort
    (out / "verbindung.json").write_text(json.dumps(asdict(v), indent=2) + "\n", encoding="utf-8")
    print(t("\nVerbinde mit {} …", "\nConnecting to {} …").format(v.server), flush=True)
    if v.weg == "ssh":
        plan = ssh_plan(v, upload, geschuetzt)
        ftp = summen = None
    else:
        passwort = getpass.getpass(t("Passwort für {} (wird nicht gespeichert): ",
                                     "Password for {} (will not be stored): ").format(v.benutzer))
        ftp = ftps_verbinden(v, passwort)
        del passwort
        plan, summen = ftps_plan(ftp, upload, geschuetzt, out / ".hochgeladen.json")
    try:
        plan_zeigen(plan)
        if not (plan.hoch or plan.pflicht_weg):
            print(t("\nAuf dem Server ist schon alles aktuell.", "\nEverything on the server is already up to date."))
            return False
        if not ja(t("\nSo nach {}:{} hochladen?", "\nUpload like this to {}:{}?").format(v.server, v.ordner)):
            print(t("Nichts geändert.", "Nothing changed."))
            return False
        fremd_loeschen = bool(plan.fremd) and ja(t(
            "Auch die {} Dateien löschen, die nicht zum Paket gehören? Sicher nur, wenn dort nichts anderes "
            "von dir liegt", "Also delete the {} files that are not part of the package? Only safe if nothing "
            "else of yours is there").format(len(plan.fremd)))
        if v.weg == "ssh":
            ssh_ausfuehren(v, upload, plan, fremd_loeschen)
        else:
            ftps_ausfuehren(ftp, upload, plan, fremd_loeschen, summen, out / ".hochgeladen.json")
    except (OSError, ftplib.Error, socket.timeout) as e:
        raise HochladenFehler(t("Abgebrochen: {}. Einfach noch einmal starten, es geht dort weiter.",
                                "Stopped: {}. Just start again, it continues where it stopped.").format(e)) from e
    finally:
        if ftp is not None:
            try:
                ftp.quit()
            except (OSError, ftplib.Error):
                pass
    print(t("\nHochgeladen. Jetzt in „Mein Artist Studio“ auf {} auf „Jetzt einlesen“ klicken.",
            "\nUploaded. Now click \"Read now\" in \"My Artist Studio\" on {}.").format(katalog))
    return True
