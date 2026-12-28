# sonoverse-prepare

**Anleitung für Künstler: deine Faircamp-Seite für Sonoverse vorbereiten**

Stand: 28. Dezember 2026 (Fassung 6) · Beta · Tool sonoverse-prepare 1.2

## 1. Worum es geht

Sonoverse ist ein gemeinsamer Katalog für Musik, die auf eigenen Faircamp-Seiten veröffentlicht wird. Deine Musik bleibt auf deinem eigenen Server. Sonoverse zeigt sie im Katalog, spielt sie im eigenen Player ab und kann, wenn du möchtest, Release Pass und Artist Pass für dich verkaufen.

Das Tool **sonoverse-prepare** läuft auf deinem Rechner. Es liest deine Faircamp-Seite, erzeugt die Katalogdatei `sonoverse.json` und baut daraus ein fertiges **Upload-Paket**: eine vollständige Kopie deiner Seite, die du statt des normalen Faircamp-Builds hochlädst. Dein Faircamp-Ordner und dein Build werden dabei nur gelesen und nie verändert.

Für jedes Release stellt dir das Tool eine einzige Frage: **„Möchtest du die Songs schützen?“** Was das bedeutet, steht in Abschnitt 3.

> Das Tool spricht Deutsch, wenn dein Rechner auf Deutsch eingestellt ist, sonst Englisch. Mit `--lang de` oder `--lang en` wählst du selbst.

## 2. Was du brauchst

- Eine fertig gebaute Faircamp-Seite (Faircamp 2), also deinen Faircamp-Ordner mit `site.eno` und den Build-Ordner, den Faircamp daraus erzeugt.
- Eine eigene Webseite oder einen Webspace, auf den du Dateien hochladen kannst (per FTP mit Verschlüsselung, kurz FTPS, oder per SSH).
- Ein Künstlerkonto bei Sonoverse. Dort bekommst du deine **Künstlerkennung** und deinen **Eigentumscode**.
- Einen Rechner mit Linux oder macOS. Unter Windows geht es mit WSL (Windows-Subsystem für Linux).
- Python 3 und ffmpeg. ffmpeg wird nur gebraucht, wenn du Songs schützen möchtest.
- Das Sonoverse-Tool (Ordner mit `sonoverse-prepare` und dem Unterordner `generator`).

> Tipp: Prüfe vorher mit `python3 --version` und `ffmpeg -version`, ob beides installiert ist. Unter Ubuntu und WSL installierst du ffmpeg mit `sudo apt install ffmpeg`.

## 3. Die wichtigste Entscheidung: Songs schützen oder nicht?

Du entscheidest das für jedes Release einzeln. Du kannst zum Beispiel deine Singles frei lassen und nur ein Album schützen. Beide Wege funktionieren mit allen Angeboten von Sonoverse, auch mit Pässen.

|  | Nicht schützen (Standard) | Schützen |
| --- | --- | --- |
| Deine Faircamp-Seite | bleibt genau so, wie sie ist | statt des Players steht dort der Knopf „Auf Sonoverse anhören“ |
| Wo die Songs abgespielt werden | Sonoverse spielt die vorhandenen Dateien deiner Seite direkt ab | nur noch über Sonoverse, verschlüsselt |
| Speicherplatz auf dem Server | nichts zusätzlich | verschlüsselte Fassung statt der offenen Dateien, etwa gleich viel |
| Einstellung am Webserver | keine | einmalig eine CORS-Freigabe (Abschnitt 6) |
| Release Pass, Artist Pass, Vorschau | gelten nur innerhalb von Sonoverse. Auf deiner eigenen Seite bleiben die Songs frei hörbar und herunterladbar. | gelten wirklich: ohne Zugang gibt es nur die Vorschau |
| Wenn Sonoverse nicht erreichbar ist | deine Seite spielt weiter alles ab | geschützte Songs sind so lange nicht hörbar |
| Nach einem Faircamp-Neubau | Tool erneut ausführen, wenn sich Releases geändert haben | Tool immer erneut ausführen und das Paket neu hochladen |

**Ehrlich gesagt:** Kein Schutz ist perfekt. Wer einen Pass hat und sich gut auskennt, kann einen Song beim Abspielen mitschneiden. Der Schutz verhindert aber, dass jemand deine Songs einfach über einen Link herunterlädt oder weitergibt, ohne bei Sonoverse Zugang zu haben.

**Unsere Empfehlung:** Lass deine Songs ungeschützt, solange du alles kostenlos anbietest. Schütze ein Release, wenn du dafür Pässe verkaufen möchtest und es nicht frei auf deiner Seite stehen soll.

## 4. Einmalig: die Datei sonoverse.eno anlegen

Lege neben die Datei `site.eno` in deinem Faircamp-Ordner eine Textdatei `sonoverse.eno` an. Faircamp selbst ignoriert sie. Mindestens diese Zeilen müssen darin stehen:

```
artist_id: deine-kennung
ownership_code: MP-XXXX-XXXX-XXXX
preview_seconds: 60
genres:
- Electronic
- Ambient
```

- `artist_id`: deine Künstlerkennung bei Sonoverse (kleine Buchstaben, Zahlen und Bindestrich).
- `ownership_code`: dein Eigentumscode aus Sonoverse. Er beweist, dass dir die Seite gehört.
- `preview_seconds`: Länge der Vorschau in Sekunden. 0 bedeutet: keine Vorschau.
- `genres`: deine Genres, eines pro Zeile.

Wichtig ist außerdem, dass in deiner `site.eno` die richtige Adresse deiner Seite als `base_url` steht, beginnend mit https://.

## 5. Schritt für Schritt

### Schritt 1: Faircamp bauen

Baue deine Seite wie gewohnt mit Faircamp. Der Build-Ordner muss aktuell sein, bevor du das Tool startest.

### Schritt 2: Tool starten

Öffne ein Terminal im Ordner des Sonoverse-Tools und starte es mit deinen Pfaden:

```
./sonoverse-prepare --site ~/faircamp/meine-seite \
    --build ~/faircamp/build \
    --out ~/sonoverse-paket
```

- `--site`: dein Faircamp-Ordner (mit `site.eno` und `sonoverse.eno`).
- `--build`: der fertige Faircamp-Build.
- `--out`: ein neuer, eigener Ordner für das Ergebnis. Er darf nicht im Faircamp-Ordner oder im Build liegen.
- Liegt deine `sonoverse.eno` woanders, gib sie mit `--extra pfad/zur/sonoverse.eno` an.

### Schritt 3: Fragen beantworten

Das Tool erklärt kurz beide Wege und fragt dann für jedes Release:

```
Songs von „Mein Album“ (8 Songs) schützen? [j/N]
```

Mit Enter übernimmst du den Vorschlag in Großbuchstaben. Beim ersten Lauf ist das „nein“, später deine letzte Antwort. Wer nicht gefragt werden möchte, gibt die Wahl direkt mit: `--protect none`, `--protect all` oder `--protect album-eins,album-zwei` (die Namen aus der Adresse des Release). Die deutschen Namen wie `--schuetzen keine` gehen weiterhin.

Geschützte Songs werden beim ersten Mal verschlüsselt. Das dauert bei langen Stücken ein paar Minuten. Bei späteren Läufen geht es schneller, weil das Tool die fertigen Dateien wiederverwendet.

### Schritt 4: Ergebnis ansehen

Im Ergebnisordner findest du:

| Ordner oder Datei | Was es ist | Hochladen? |
| --- | --- | --- |
| upload/ | deine vollständige Seite für den Server, inklusive sonoverse.json | Ja, den Inhalt |
| upload/sonoverse/ | verschlüsselte Songs, Vorschauen und die CORS-Datei .htaccess (nur bei geschützten Releases) | Ja, ist in upload/ enthalten |
| CORS-EINSTELLUNG.txt | die passende Zeile für deinen Webserver (englisch: CORS-SETTING.txt) | Nein |
| auswahl.json | deine Antworten, als Vorschlag für den nächsten Lauf | Nein |
| .schluessel/ | die Schlüssel deiner geschützten Songs | Nein, niemals. Gut aufheben. |
| .stream/ | Zwischenspeicher, damit der nächste Lauf schneller geht | Nein |
| verbindung.json | Server, Benutzer und Ordner vom letzten Hochladen (ohne Passwort) | Nein |

> Zur Sicherheit prüft das Tool am Ende, dass in geschützten Releases keine offene Audiodatei und kein Link darauf übrig ist. Findet es doch etwas, bricht es mit einer Meldung ab und du lädst nichts hoch.

### Schritt 5: Hochladen

Am Ende fragt das Tool: „Jetzt auf deinen Server hochladen? \[j/N\]“. Am einfachsten antwortest du mit `j` und lässt es das Hochladen erledigen. Es fragt dann nach:

- **Weg:** `ftps` (FTP mit Verschlüsselung, das bietet fast jeder Webspace) oder `ssh` (eigener Server oder Webspace mit SSH-Zugang).
- **Server, Port, Benutzername:** stehen im Kundenmenü deines Anbieters, oft unter „FTP-Zugang“ oder „SFTP/SSH“.
- **Ordner:** dort, wo bisher deine Faircamp-Seite auf dem Server liegt. Bei vielen Webspaces ist das `/`.
- **Passwort:** nur bei `ftps`. Es wird nicht angezeigt und nirgends gespeichert. Bei `ssh` fragt ssh selbst danach, oder dein SSH-Schlüssel wird benutzt.

Bevor etwas passiert, zeigt das Tool dir, was es hochlädt und was es löscht:

- **Wird hochgeladen:** alle neuen und geänderten Dateien.
- **Wird gelöscht:** nur die alten offenen Songs geschützter Releases. Ohne das wäre der Schutz wirkungslos.
- **Bleibt:** Dateien auf dem Server, die nicht zum Paket gehören. Löschen nur, wenn du ausdrücklich ja sagst.

Erst nach deinem `j` geht es los. Beim nächsten Mal schlägt das Tool deine Angaben vom letzten Mal vor, und es lädt nur hoch, was sich geändert hat. Nur hochladen, ohne alles neu zu erzeugen:

```
./sonoverse-prepare --upload-only --out ~/sonoverse-paket
```

### Lieber selbst hochladen?

Das Tool hat auf deinem Rechner einen Ordner namens `upload` angelegt. Darin liegt deine fertige Seite. Öffne diesen Ordner und lade **alles, was darin liegt,** auf deinen Server, und zwar dorthin, wo bisher deine Faircamp-Seite liegt. Den Faircamp-Build selbst lädst du nicht mehr hoch. Bei geschützten Releases musst du die alten Audiodateien dieser Releases auf dem Server selbst löschen.

> Achte darauf, dass dein Upload-Programm auch versteckte Dateien überträgt (Dateien, die mit einem Punkt beginnen). Die Datei `sonoverse/.htaccess` wird für Apache gebraucht.

### Schritt 6: Nur bei geschützten Songs: Freigabe einrichten

Nur wenn du Songs schützt: Richte die Freigabe ein, wie in Abschnitt 6 beschrieben. Ohne sie kann Sonoverse geschützte Songs nicht abspielen. Ungeschützte Songs brauchen das nicht.

### Schritt 7: In Sonoverse einlesen

Sonoverse liest deine `sonoverse.json` regelmäßig von selbst. Schneller geht es, wenn du in „Mein Artist Studio“ auf „Jetzt einlesen“ klickst. Danach siehst du deine Releases im Katalog.

## 6. Die Freigabe für geschützte Songs (CORS)

> Diesen Abschnitt brauchst du nur, wenn du mindestens ein Release schützt. Ungeschützte Songs brauchen keine Freigabe.

### Worum geht es?

Geschützte Songs liegen verschlüsselt auf deinem eigenen Server. Wenn jemand sie auf Sonoverse anhört, holt der Player die Dateien direkt von dort. Browser lassen das aus Sicherheitsgründen nur zu, wenn dein Server ausdrücklich zustimmt. Diese Zustimmung nennen wir **Freigabe** (Fachbegriff: CORS). Sie gilt nur für den Ordner `sonoverse/` und nur für Sonoverse. Der Rest deiner Seite bleibt, wie er ist.

### Schritt 1: Welche Art von Server hast du?

| Woran du es erkennst | Was das ist | Weiter mit |
| --- | --- | --- |
| Du lädst deine Seite per FTP oder über ein Kundenmenü bei einem Anbieter hoch und hast selbst nichts installiert. | Gemieteter Webspace. Dort läuft fast immer der Webserver Apache. | Weg A |
| Du hast einen eigenen Server gemietet und den Webserver Caddy oder nginx selbst eingerichtet. | Eigener Server | Weg B |
| Du weißt es nicht. | Kein Problem. | Weg A. Die Prüfung in Schritt 2 sagt dir, ob es geklappt hat. |

### Weg A: Gemieteter Webspace (Apache)

Meist musst du hier nichts einstellen. Das Tool legt eine kleine Datei mit dem Namen `.htaccess` in den Ordner `sonoverse/`. Sie enthält die Freigabe und muss nur mit hochgeladen werden.

**1. Versteckte Dateien sichtbar machen.** Dateien, deren Name mit einem Punkt beginnt, sind „versteckt“. Viele FTP-Programme zeigen und übertragen sie erst, wenn du das einschaltest. In FileZilla: Menü „Server“, dann „Anzeigen versteckter Dateien erzwingen“.

**2. Hochladen.** Am einfachsten mit dem Tool selbst (Schritt 5), es nimmt die `.htaccess` automatisch mit. Wer selbst hochlädt: Öffne den Ordner `upload` und lade alles, was darin liegt, dorthin, wo bisher deine Faircamp-Seite liegt (wie in Schritt 5). Schau danach auf dem Server nach, ob im Ordner `sonoverse/` die Datei `.htaccess` liegt.

**3. Prüfen.** Weiter mit Schritt 2 unten.

### Es klappt trotzdem nicht?

Manche Anbieter erlauben diese Einstellung nicht oder nur auf Nachfrage. Schreib dann an den Support deines Anbieters. Diesen Text kannst du kopieren:

```
Hallo, bitte erlaubt für den Ordner /sonoverse/ meiner Webseite den
HTTP-Header „Access-Control-Allow-Origin: https://sonoverse.org“ (CORS).
Ich möchte Audiodateien aus diesem Ordner auf https://sonoverse.org abspielen.
Funktioniert dafür die Datei .htaccess in diesem Ordner, oder muss das
bei euch eingestellt werden? Danke!
```

Geht es bei deinem Anbieter gar nicht, lass die Songs ungeschützt. Deine Musik ist dann trotzdem bei Sonoverse dabei.

### Weg B: Eigener Server mit Caddy oder nginx

Hier trägst du die Freigabe einmal selbst ein. Den passenden Text findest du nach jedem Lauf auch in der Datei `CORS-EINSTELLUNG.txt` im Ergebnisordner.

**Caddy:** Öffne die Datei `/etc/caddy/Caddyfile` und füge im Block deiner Seite diese Zeile hinzu:

```
header /sonoverse/* Access-Control-Allow-Origin "https://sonoverse.org"
```

Danach Caddy neu laden:

```
sudo systemctl reload caddy
```

**nginx:** Öffne die Konfiguration deiner Seite (meist unter `/etc/nginx/sites-available/`) und füge im server-Block hinzu:

```
location /sonoverse/ {
    add_header Access-Control-Allow-Origin "https://sonoverse.org" always;
}
```

Danach prüfen und neu laden:

```
sudo nginx -t && sudo systemctl reload nginx
```

### Schritt 2: Prüfen, ob es geklappt hat

Öffne „Mein Artist Studio“ auf sonoverse.org und klicke auf „Jetzt einlesen“. Sonoverse prüft dabei die Freigabe und zeigt darunter eins von drei Ergebnissen:

| Anzeige | Bedeutung | Was tun? |
| --- | --- | --- |
| ✓ Alles in Ordnung | Deine geschützten Songs lassen sich abspielen. | Nichts, fertig. |
| ✗ Dein Server erlaubt das Abspielen noch nicht | Die Dateien sind da, aber die Freigabe fehlt. | Weg A oder B noch einmal prüfen, bei Webspace den Support fragen. |
| ? Nicht erreichbar | Sonoverse findet die geschützten Songs nicht auf deinem Server. | Ist der Ordner sonoverse/ vollständig hochgeladen? |

Die gleiche Anleitung steht auch auf sonoverse.org unter „/de/hilfe/freigabe/“. Bei einem Problem verlinkt das Artist Studio direkt dorthin.

## 7. Nach einem Faircamp-Neubau

- **Mit geschützten Releases:** Führe das Tool nach jedem Neubau erneut aus und lade `upload/` neu hoch. Sonst stünden die offenen Dateien aus dem neuen Build wieder auf deiner Seite.
- **Nur ungeschützte Releases:** Lädst du deinen normalen Build hoch, findet Sonoverse die neuen Adressen deiner Songs beim nächsten Einlesen selbst. Hast du Releases hinzugefügt, umbenannt oder entfernt, führe das Tool aus, damit auch die `sonoverse.json` stimmt.
- Benutze immer denselben Ergebnisordner (`--out`). Dann werden deine Schlüssel und Antworten wiederverwendet und nichts muss neu verschlüsselt werden.

## 8. Meinung geändert? Der Weg zurück

- **Schutz einschalten oder ausschalten:** Tool erneut starten, die Frage anders beantworten, `upload/` neu hochladen und in Sonoverse einlesen.
- **Ganz zurück zur normalen Seite:** Lade einfach wieder deinen normalen Faircamp-Build hoch. Dein Original liegt unverändert auf deinem Rechner.
- **Wichtig:** Was vorher ungeschützt auf deiner Seite lag, kann schon jemand heruntergeladen haben. Der Schutz wirkt nur für die Zukunft.

## 9. Wichtige Hinweise

- Den Ordner `.schluessel/` niemals hochladen und gut aufheben, zum Beispiel in deiner Datensicherung. Geht er verloren, verschlüsselt das Tool beim nächsten Lauf alles neu. Das funktioniert, dauert aber.
- Wer seine Schlüssel wechseln möchte, startet das Tool mit `--new-keys`.
- Das Tool lädt nur hoch, wenn du es bestätigst. Dein Passwort speichert es nie.
- Geschützte Songs sind nur über Sonoverse hörbar. Ist Sonoverse gerade nicht erreichbar, sind sie so lange stumm. Deine Seite selbst bleibt erreichbar.

## 10. Wenn etwas nicht klappt

| Meldung oder Problem | Was du tun kannst |
| --- | --- |
| „… ist kein fertiger Faircamp-Build“ | Bei `--build` den Ordner angeben, in dem die index.html deiner gebauten Seite liegt. |
| „sonoverse.eno fehlt“ | Datei wie in Abschnitt 4 anlegen oder mit `--extra` angeben. |
| „--out darf nicht in --site oder --build liegen“ | Einen eigenen Ordner außerhalb wählen, z. B. \~/sonoverse-paket. |
| „Anmeldung oder Ordner abgelehnt“ | Benutzername, Passwort und Ordner im Kundenmenü deines Anbieters prüfen. |
| Geschützte Songs spielen in Sonoverse nicht | In „Mein Artist Studio“ auf „Jetzt einlesen“ klicken und dem Hinweis folgen (Abschnitt 6). Ist der Ordner sonoverse/ vollständig hochgeladen? |
| Einlesen in Sonoverse schlägt fehl | Liegt sonoverse.json im Hauptverzeichnis deiner Seite? Stimmen Künstlerkennung und Eigentumscode? |
| ffmpeg nicht gefunden | ffmpeg installieren (nur für geschützte Songs nötig). |

Fragen? Schreib an [ben@sonoverse.org](mailto:ben@sonoverse.org).
