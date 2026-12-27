"""Tests fürs Hochladen ohne Netz (Ben, 27.12.2026): python3 -I generator/test_hochladen.py
Der Weg über echte Server wird gegen einen lokalen Testserver geprüft."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hochladen as h  # noqa: E402


class HochladenTests(unittest.TestCase):
    def test_lokales_paket_nie_auf_echten_server(self):
        v = h.Verbindung(server="ftp.example.com")
        with self.assertRaises(h.HochladenFehler):
            h.ziel_pruefen(v, "http://localhost:8400")
        for lokal in ("127.0.0.1", "localhost", "kiste.test", "[::1]"):
            h.ziel_pruefen(h.Verbindung(server=lokal), "http://localhost:8400")
        h.ziel_pruefen(v, "https://sonoverse.org")

    def test_nur_geschuetzte_ordner_muessen_weg(self):
        plan = h._einordnen(h.Plan(), ["album/mp3/a.mp3", "album-x/b.mp3", ".htaccess", "marktplatz/"],
                            ["album"])
        self.assertEqual(plan.pflicht_weg, ["album/mp3/a.mp3"])
        self.assertEqual(plan.fremd, [".htaccess", "album-x/b.mp3", "marktplatz/"])

    def test_filter_schuetzt_sonderzeichen_und_ordner(self):
        self.assertEqual(h._filter_muster("a [1]*.mp3"), "/a \\[1]\\*.mp3")
        self.assertEqual(h._filter_muster("marktplatz/"), "/marktplatz/***")


if __name__ == "__main__":
    unittest.main()
