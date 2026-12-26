# Entwicklungsumgebung

## Lokale TEST-Umgebung

Die gebaute Web-App läuft lokal unter [http://127.0.0.1:8080](http://127.0.0.1:8080). PostgreSQL 17.12 läuft auf `127.0.0.1:55439`. Die Datenbank `vtt_test` enthält die importierte Kampagne **Legacy TEST**. Die portable PostgreSQL-Installation, Datenbankdateien und Zugangsparameter liegen im ignorierten Verzeichnis `.vtt-local`. Die Python-Pakete der Webanwendung sind in `.venv-vtt` installiert.

Öffne PowerShell im Projektordner. Lege beim ersten Start dein Betriebskonto an und ordne es ausdrücklich als Spielleitung der Testkampagne zu. Der Befehl fragt das neue Passwort verdeckt ab.

```powershell
.\.venv-vtt\Scripts\python.exe -B .\.vtt-local\run.py flask --app vtt vtt bootstrap-admin spielleitung --display-name "Spielleitung" --campaign legacy-test
```

Melde dich anschließend auf der Startseite an. Öffne **Legacy TEST** und **Kampagne verwalten**. Erstelle dort eine Spieler- oder Gasteinladung. Nach der Annahme aktualisierst du die Verwaltungsseite und gibst den gewünschten Charakter frei. Für den Wechsel zwischen DM und Spieler auf demselben Rechner eignen sich getrennte Browserprofile.

Mit bestehenden Konten meldest du dich wie bisher an. Seit Release 0.2 sind in der Spielleitung **Offene Gegenstandsanfragen** verfügbar. Auf dem Charakterbogen findest du Inventaränderungen, Platzverbrauch unter **Zauber** und unter **Aktionen** Würfe, temporäre TP, Schaden, Zustände und Rasten. Der **Verlauf** führt die Änderungen zusammen.

Das **Journal** ist von der Kampagnenseite aus erreichbar. Die Spielleitung sieht nach der Übernahme drei Legacy-Themen mit neun Einträgen. Über **Mit Kampagne teilen** gibst du ein Thema ausdrücklich frei. Mitspielende können in freigegebenen Journalthemen schreiben. Freigegebene Sitzungsnotizen können sie lesen.

Mit der Spielleitung öffnest du **Legacy TEST → DM-Dashboard**. Unter **Gruppe** legst du Charaktere und NSCs an, unter **Monster** pflegst du Definitionen und Aktionen und unter **Stammdaten** Gegenstände und Zauber. **Kampagne verwalten** führt zu den bestehenden Einladungen und Freigaben.

Öffne unter **Begegnungen** einen Legacy-Entwurf oder erstelle eine neue Begegnung. Füge Charaktere und Monster hinzu, setze die Initiative oder würfle fehlende Werte und starte die Begegnung. Bei Gleichstand gilt die Reihenfolge des Hinzufügens. **Nächster Zug** wechselt nach dem letzten Beteiligten in die nächste Runde. Monster-TP werden pro Instanz erfasst. Zum Ändern der Charakter-TP öffnest du den jeweiligen Bogen.

Für Release 0.4 öffnest du **Legacy TEST → Battle Maps**. Die übernommenen Karten sind zunächst private Entwürfe. Öffne eine Karte, füge unter **Token hinzufügen** einen Charakter oder ein Monster hinzu und ziehe ihn auf die gewünschte Position. Unter **Karteneinstellungen** lassen sich Rasterabstände, Ursprung, Rasteranzeige und Ausrichtung ändern. Mit **Karte freigeben** wird die Karte in der Spielerliste sichtbar. Mitspielende können ausschließlich Tokens ihnen freigegebener Charaktere bewegen. **Live verbunden** zeigt die aktive WebSocket-Verbindung an. Für den Test mit zwei Rollen eignen sich weiterhin getrennte Browserprofile.

Porträts erscheinen auf den Tokens. Als Spielleitung wählst du unter **Tokens** eine Figur aus und lädst mit **Tokenbild** ein Bild hoch oder ersetzt es. Das Bild gilt für diese Figur auf allen Karten der Kampagne. Fehlt ein Bild, zeigt der Token die Initialen.

Der Prozess ist an die Loopback-Adresse gebunden. Falls die lokale Umgebung nach einem Neustart noch nicht läuft, starte PostgreSQL und dann den Webprozess. Bei bereits laufendem PostgreSQL genügt der zweite Befehl.

```powershell
.\.vtt-local\pgsql\bin\pg_ctl.exe start -D .\.vtt-local\pgdata -l .\.vtt-local\postgres.log -w
.\.venv-vtt\Scripts\python.exe -B .\.vtt-local\run.py vtt
```

## Werkzeuge bei der Bestandsaufnahme

| Werkzeug | Beobachtung |
| --- | --- |
| Windows PowerShell | 5.1.26100.8972 |
| Python | Python Launcher `py` mit Python 3.12. Das Projekt-`venv` verwendet Python 3.12.3, SQLite 3.45.1 und Tk 8.6. `python` im PATH zeigte auf den WindowsApps-Alias. |
| Git | 2.45.1.windows.1. Bestehende Änderungen betreffen unter anderem die Datenbank, Medien und versionierten Bytecode. |
| PyCharm | Ausführungsumgebung und bereitgestelltes `rg` stammen aus der lokalen PyCharm-Installation. |
| Node.js und npm | Node v24.22.1, npm 11.19.1 über den JetBrains-Runtime-Pfad. Prüfen, ob diese Werkzeuge auch in einer selbst gestarteten Shell verfügbar sind. In PowerShell wurde `npm.cmd` verwendet. |
| Docker, Compose, PostgreSQL, Caddy, SQLite-CLI | Die zugehörigen CLI-Befehle wurden im aktuellen PATH nicht gefunden. Installationen außerhalb des PATH liegen außerhalb des Prüfumfangs. SQLite ist über Pythons Standardbibliothek verfügbar. |
| WSL | `wsl.exe` ist vorhanden. Die Abfrage meldete, dass WSL nicht eingerichtet ist. |
| Python-Pakete | Im `venv` sind Flask 3.1.0, Pillow 11.0.0, tkinter-tooltip 3.1.0 und pygame 2.6.1 vorhanden. pygame fehlt in `requirements.txt`. SQLAlchemy, Alembic, Flask-SocketIO, psycopg und pytest wurden dort nicht gefunden. |

Das Root-`.gitignore` aus Release 0.1 erfasst lokale Python-/Node-Artefakte und `.vtt-local`. Bereits versionierte Legacy-Dateien bleiben im bisherigen Workflow erfasst.

## Sichere Bestandsprüfung

Aus dem Repository-Stamm. Die Befehle installieren keine Pakete und schreiben keine Anwendungsdaten.

```powershell
py -0p
.\venv\Scripts\python.exe -B --version
node --version
npm.cmd --version
git status --short

@'
from pathlib import Path
import sqlite3

source = Path("assets.db").resolve()
with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as db:
    db.execute("PRAGMA query_only=ON")
    print(db.execute("PRAGMA integrity_check").fetchall())
    print(db.execute("PRAGMA foreign_key_check").fetchall())
'@ | .\venv\Scripts\python.exe -B -
```

Der Desktop-Einstieg ist `main_window.py`. Relative Datenbank- und Medienpfade erwarten im Regelbetrieb den Repository-Stamm. Für spätere Legacy-Tests einen separaten Arbeitsbaum oder eine vollständige isolierte Kopie mit eigener `assets.db` verwenden. `unittest` gehört zur Standardbibliothek. Die zwei Testmodule importieren Altmodule, ändern zeitweise das Arbeitsverzeichnis und erzeugen beschreibbare Testkopien. Bei der Bestandsaufnahme wurden sie nur gelesen. Für eine spätere Baseline die beiden Dateien separat in frischen Python-Prozessen mit `unittest discover -s tests -p test_journal.py` bzw. `unittest discover -s tests -p test_mp_overrides.py` ausführen. Import- und DDL-Effekte bleiben damit auf die isolierte Umgebung begrenzt.

## Webanwendung auf einer frischen Entwicklungsumgebung

Installiere Python 3.12 und Node 24. Verwende für TEST eine eigene PostgreSQL-Datenbank. `compose.vtt.yaml` bietet dafür einen lokalen PostgreSQL-Dienst auf Port 5433. Setze `VTT_POSTGRES_PASSWORD` lokal, bevor du den Dienst mit `docker compose -f compose.vtt.yaml -p dnd-vtt-test up -d` startest. Eine native PostgreSQL-Installation mit einer dedizierten Datenbank ist ebenfalls möglich.

Setze im Prozess `VTT_DATABASE_URL` nach dem Muster `postgresql+psycopg://USER:URL_ENCODED_PASSWORD@127.0.0.1:5433/vtt_test`. Zugangsdaten gehören ausschließlich in lokale Laufzeitkonfiguration. Optional lässt sich `VTT_ORIGIN` festlegen. Der Standard ist `http://127.0.0.1:8080`. Bei einem anderen HTTP-Port auch `VTT_PORT` setzen. `python -m vtt` startet Flask-SocketIO unter gevent für HTTP und WebSocket auf demselben Port. [Flask-SocketIO Deployment](https://flask-socketio.readthedocs.io/en/stable/deployment.html)

```powershell
py -3.12 -m venv .venv-vtt
.\.venv-vtt\Scripts\python.exe -m pip install -r requirements-vtt.txt
npm.cmd --prefix web ci
npm.cmd --prefix web run build
.\.venv-vtt\Scripts\python.exe -B -m alembic upgrade head
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt create-campaign legacy-test "Legacy TEST"
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt bootstrap-admin spielleitung --display-name "Spielleitung" --campaign legacy-test
.\.venv-vtt\Scripts\python.exe -B -m vtt
```

Die gebaute React-Oberfläche und die API laufen unter derselben Origin. Im Vite-Entwicklungsmodus startest du `npm.cmd --prefix web run dev` und setzt für das Backend `VTT_ORIGIN=http://127.0.0.1:5173`. Der Vite-Proxy leitet API-Anfragen an Port 8080 weiter.

### Legacy-Import

Arbeite aus einer abgeschlossenen SQLite-Kopie. Schließe für eine Dateikopie vorher den Desktop, prüfe auf WAL- und Journaldateien und lege die Kopie in einem geschützten lokalen Verzeichnis ab. Der Dry Run zeigt Zahlen und Befundcodes. Der Import öffnet die Quelle lesend und übernimmt Rohzeilen, Zuordnungen und aktive Daten in einer PostgreSQL-Transaktion.

```powershell
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt import-legacy .vtt-local\legacy-snapshot.sqlite --campaign legacy-test --media-root . --dry-run
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt import-legacy .vtt-local\legacy-snapshot.sqlite --campaign legacy-test --media-root .
```

Dieselbe Quelle und Mapping-Version ergeben bei Wiederholung `already_imported`. Für einen geänderten Snapshot legst du eine eigene Testkampagne an. Mit `--media-root` prüft der Import die Dateireferenzen und übernimmt beim ersten Import die zugeordneten Porträts.

Neue Importe übernehmen das Journal als DM-private Themen. Für eine bereits unter 0.1 importierte Kampagne zuerst die TEST-Datenbank sichern, `alembic upgrade head` ausführen und dann das Journal einmalig aus dem Staging übernehmen.

```powershell
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt activate-journal --campaign legacy-test
```

Wiederholungen fügen keine doppelten Themen oder Einträge hinzu. Der vorhandene Importbericht dokumentiert weiter die ursprüngliche Zuordnung der Legacy-Zeilen.

Für einen vorhandenen Legacy-Import aktiviert Release 0.3 Monster und Begegnungsentwürfe nach der Alembic-Migration aus demselben Staging.

```powershell
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt activate-dm --campaign legacy-test
```

Wiederholungen legen weder weitere Instanzen an noch überschreiben sie bearbeitete Monster oder Entwürfe. Der ursprüngliche Quellwert bleibt für jeden Importdatensatz nachvollziehbar.

Für vorhandene Legacy-Importe lassen sich die Kartenbilder nach der Alembic-Migration und der Aktivierung der Begegnungen lokal übernehmen.

```powershell
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt activate-maps --campaign legacy-test --media-root .
```

Der Befehl lädt ausschließlich die referenzierten Bilder aus dem lokalen Ordner `maps`. Sie liegen nach der Übernahme als WebP in PostgreSQL und werden beim Datenbankbackup mitgesichert. Das erstellte Raster übernimmt die Abstände aus dem früheren 800-Pixel-Canvas auf die Originalproportionen. Verknüpfte Gegner werden auf Startfelder gesetzt, weil ihre früheren Positionen nur im laufenden Desktopprozess existierten. Der Befehl lässt sich wiederholen. PNG, JPEG und WebP bis 12 MB und 24 Megapixel werden unterstützt. Die gerenderte Textur hat maximal 4096 Pixel an der längsten Seite.

Für eine bereits importierte Kampagne lassen sich die Tokenbilder nach `alembic upgrade head` ergänzen.

```powershell
.\.venv-vtt\Scripts\python.exe -B -m flask --app vtt vtt activate-portraits --campaign legacy-test --media-root .
```

Der Befehl verwendet `character.portrait_id` für `images/<ID>.png` und `enemies.portrait_id` für `enemy/<Dateiname>`. Er ergänzt fehlende Zuordnungen aus dem vorhandenen Import und behält bereits gespeicherte Bilder bei. Die Bilder liegen als WebP mit bis zu 256 × 256 Pixeln in `token_portraits`. Lade eine geöffnete Battle Map anschließend neu.

### Tests und Wiederherstellung

- `python -B -m alembic check` vergleicht die migrierte Datenbank mit den Modellen.
- `VTT_WEB_ROOT` kann auf ein alternatives Verzeichnis mit einem gebauten Frontend zeigen. Damit lässt sich der neue Build vor dem lokalen Betriebswechsel getrennt testen.
- `python -B -m unittest discover -s tests_vtt -v` verwendet `VTT_TEST_DATABASE_URL` für eine separate lokale Datenbank namens `vtt_check`. Der Testlauf erzeugt darin ein isoliertes Schema und nutzt synthetische Fixtures. Abgedeckt sind Konten, Rollen, Kampagnengrenzen, Sitzungen, CSRF, parallele Einladungsannahme, Import, HP-Revisionen und zehn gleichzeitig aktive Sitzungen.
- Für den Browser-Test eine eigene lokale Datenbank `vtt_browser` mit Alembic migrieren. `VTT_E2E_RUN` erhält eine eindeutige 6–12 Zeichen lange Kennung, `VTT_E2E_PASSWORD` ein neues zufälliges Testpasswort. Dann `python -B -m tests_vtt.browser_seed` ausführen und die Web-App mit `VTT_ORIGIN=http://127.0.0.1:8081` und `VTT_PORT=8081` starten. `npm.cmd --prefix web run test:e2e` nutzt dieselbe Kennung und dasselbe Testpasswort. `VTT_E2E_BROWSER=chrome` verwendet lokales Chrome. Der Ablauf deckt Einladung, Charakterfreigabe, HP-Konflikt, Würfeln, Zauberplatzverbrauch, eine Gegenstandsfreigabe und das Teilen eines Journalthemas ab.
- Für die Wiederherstellung `pg_dump --format=custom` lokal gegen TEST ausführen. Mit `pg_restore --single-transaction --exit-on-error` in eine **separate leere** PostgreSQL-Datenbank zurücksichern. Ein Restore enthält auch gespeicherte Anmelde- und Sitzungsdaten und bleibt entsprechend geschützt. Bei der 0.1-Abnahme wurden alle 18 Zieltabellen, die 1.083 Quellzeilen samt Typen und die Übernahme von HP und Rettungswürfen überprüft.

### Anmeldeillustration

Die Illustration wurde mit dem integrierten ImageGen-Werkzeug erstellt. [forest-gate.png](../web/src/assets/forest-gate.png)

> Stylized concept illustration for the right side of a dark tabletop roleplaying application’s sign-in page. Portrait composition 2:3. A narrow, winding footpath from the foreground to a distant weathered stone arch in a deep ancient pine forest on steep mountain slopes at misty dusk. An original realistic digital oil painting with finely textured strokes, charcoal and moss-black greens, low-contrast olive fog, and a small shaft of warm muted amber light behind the arch. Restrained, cinematic, atmospheric depth, foreground edges in deep shade, central path visible. Full bleed; no characters, no weapons, no interface, no lettering, no logo, no watermark.
