# sonoverse-prepare

[Deutsch](README.de.md)

sonoverse-prepare prepares a finished [Faircamp](https://simonrepp.com/faircamp/) site for
[Sonoverse](https://sonoverse.org) and uploads it to your server if you like. Your music stays on your own
server. Sonoverse shows it in its catalog and plays it in its own player.

For each release the tool asks one question: **"Do you want to protect the songs?"**

- **No (default):** your site stays as it is. Sonoverse plays the existing files of your Faircamp site directly.
- **Yes:** the open audio files of the release are left out of the upload package. Instead it contains encrypted
  songs (HLS, AES-128) and a short preview. Sonoverse only hands out the key to listeners with access. Your web
  server must allow Sonoverse to read these files (CORS).

Your Faircamp folder and build are only read, never changed.

## Requirements

- Linux or macOS (on Windows: WSL)
- Python 3.10 or newer with the package `cryptography` (`pip install -r requirements.txt`, on Debian/Ubuntu
  `sudo apt install python3-cryptography`)
- ffmpeg, only if you want to protect songs
- rsync, only if you upload via SSH
- An artist account on Sonoverse (artist ID and ownership code)

## Quick start

1. Copy [example/sonoverse.eno](example/sonoverse.eno) next to `site.eno` in your Faircamp folder and fill in
   your artist ID and ownership code.
2. Build your site with Faircamp.
3. Run:

   ```sh
   ./sonoverse-prepare --site ~/faircamp/my-site --build ~/faircamp/build --out ~/sonoverse-package
   ```

4. Answer the questions. At the end the tool offers to upload the site (FTP with TLS or SSH). It shows what it
   will upload and delete, and only starts after you say yes. Passwords are never stored.
5. In "My Artist Studio" on sonoverse.org, click "Read now".

Options: `--protect none|all|<release>,…` (no questions), `--upload` (upload without asking),
`--upload-only` (upload an existing package), `--new-keys`, `--lang en|de`. See `./sonoverse-prepare --help`.

The tool speaks English, or German if your system language is German.

## Guide

A step-by-step guide for artists without technical knowledge:
[English](docs/sonoverse-prepare-guide-en.docx) · [Deutsch](docs/sonoverse-prepare-anleitung-de.docx)

## Important

- Never upload or share the folder `.schluessel/` in your output folder. It holds the keys of your protected
  songs. Keep it safe.
- Always use the same output folder, so keys and answers are reused.

## Tests

```sh
python3 -I generator/test_hochladen.py
```

## License

[GNU Affero General Public License v3.0](LICENSE)
