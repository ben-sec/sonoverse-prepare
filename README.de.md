# sonoverse-prepare

[English](README.md)

sonoverse-prepare bereitet eine fertig gebaute [Faircamp](https://simonrepp.com/faircamp/)-Seite für
[Sonoverse](https://sonoverse.org) vor und lädt sie auf Wunsch auf deinen Server. Deine Musik bleibt auf deinem
eigenen Server. Sonoverse zeigt sie im Katalog und spielt sie im eigenen Player ab.

Für jedes Release stellt das Werkzeug eine Frage: **„Möchtest du die Songs schützen?“**

- **Nein (Standard):** Deine Seite bleibt, wie sie ist. Sonoverse spielt die vorhandenen Dateien deiner
  Faircamp-Seite direkt ab.
- **Ja:** Die offenen Audiodateien des Release fehlen im Upload-Paket. Stattdessen liegen dort verschlüsselte
  Songs (HLS, AES-128) und eine kurze Vorschau. Den Schlüssel gibt Sonoverse nur an Hörer mit Zugang heraus.
  Dein Webserver muss Sonoverse das Lesen dieser Dateien erlauben (CORS).

Dein Faircamp-Ordner und dein Build werden nur gelesen und nie verändert.

## Was du brauchst

- Linux oder macOS (unter Windows: WSL)
- Python 3.10 oder neuer mit dem Paket `cryptography` (`pip install -r requirements.txt`, unter Debian/Ubuntu
  `sudo apt install python3-cryptography`)
- ffmpeg, nur wenn du Songs schützen möchtest
- rsync, nur wenn du per SSH hochlädst
- Ein Künstlerkonto bei Sonoverse (Künstlerkennung und Eigentumscode)

## Schnellstart

1. Kopiere [example/sonoverse.eno](example/sonoverse.eno) neben die `site.eno` in deinem Faircamp-Ordner und
   trage Künstlerkennung und Eigentumscode ein.
2. Baue deine Seite mit Faircamp.
3. Starte:

   ```sh
   ./sonoverse-prepare --site ~/faircamp/meine-seite --build ~/faircamp/build --out ~/sonoverse-paket
   ```

4. Beantworte die Fragen. Am Ende bietet das Werkzeug an, die Seite hochzuladen (FTP mit TLS oder SSH). Es
   zeigt vorher, was es hochlädt und löscht, und legt erst nach deinem Ja los. Passwörter werden nie
   gespeichert.
5. Klicke in „Mein Artist Studio“ auf sonoverse.org auf „Jetzt einlesen“.

Optionen: `--protect none|all|<release>,…` (ohne Fragen), `--upload` (ohne Rückfrage hochladen),
`--upload-only` (fertiges Paket nur hochladen), `--new-keys`, `--lang en|de`. Mehr mit
`./sonoverse-prepare --help`. Die deutschen Optionsnamen (`--schuetzen`, `--nur-hochladen` …) gehen auch.

Das Werkzeug spricht Deutsch, wenn dein System auf Deutsch eingestellt ist, sonst Englisch.

## Anleitung

Schritt für Schritt, auch ohne Technikwissen:
[Deutsch](docs/sonoverse-prepare-anleitung-de.docx) · [English](docs/sonoverse-prepare-guide-en.docx)

## Wichtig

- Den Ordner `.schluessel/` im Ergebnisordner niemals hochladen oder weitergeben. Darin liegen die Schlüssel
  deiner geschützten Songs. Gut aufheben.
- Immer denselben Ergebnisordner benutzen, dann werden Schlüssel und Antworten wiederverwendet.

## Tests

```sh
python3 -I generator/test_hochladen.py
```

## Lizenz

[GNU Affero General Public License v3.0](LICENSE)
