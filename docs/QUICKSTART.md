# DND-Assistant – Projektüberblick und Kurzanleitung

Die Web-App unterstützt Kampagnen, Charaktere, Begegnungen, Journal und interaktive Battle Maps. Der Stand umfasst Release 0.4 einschließlich Tokenporträts. **Legacy TEST** enthält die bereits übernommenen Inhalte aus der Desktop-Anwendung.

## Web-App öffnen

Öffne die lokale Web-App und melde dich mit deinem VTT-Konto an. Neue Spieler- und Gastkonten werden über einen Einladungslink angelegt. Für einen Test mit mehreren Rollen auf demselben Rechner öffnest du die App in getrennten Browserprofilen. [Lokale Web-App](http://127.0.0.1:8080)

Falls die vorbereitete TEST-Umgebung nach einem Rechnerneustart noch nicht läuft, führe die Befehle in PowerShell im Projektordner aus. Bei bereits laufendem PostgreSQL genügt der zweite Befehl.

```powershell
.\.vtt-local\pgsql\bin\pg_ctl.exe start -D .\.vtt-local\pgdata -l .\.vtt-local\postgres.log -w
.\.venv-vtt\Scripts\python.exe -B .\.vtt-local\run.py vtt
```

## Eine neue Kampagne starten

1. Melde dich mit dem **Betriebskonto (ADMIN)** an. Öffne **Deine Kampagnen → Neue Kampagne**, gib den Kampagnennamen ein und klicke **Kampagne anlegen**. Die App öffnet das **DM-Dashboard** und trägt dein Konto als Spielleitung (DM) ein.
2. Öffne **Gruppe → Charakter oder NSC anlegen**. Wähle **Spielercharakter** oder **NSC** und erfasse Name, Klasse, Spezies, Stufe, maximale Trefferpunkte (TP), Rüstungsklasse und Attribute.
3. Lege unter **Monster** die Gegner für die Runde an. Unter **Stammdaten → Gegenstände** kannst du Startausrüstung erfassen, die deine Gruppe anschließend aus dem Kampagnenkatalog anfragt.
4. Öffne **Kampagne verwalten → Einladungen**. Wähle **Mitspielend** für Spielerinnen und Spieler oder **Gast** für Lesezugriff. Klicke **Einladung erstellen** und kopiere den vollständigen Link. Jede Einladung gilt 48 Stunden und kann einmal verwendet werden. Offene Links lassen sich widerrufen.
5. Die eingeladene Person öffnet den Link und legt mit Anzeigename, Benutzername und eigenem Passwort ein Konto an. Hat sie bereits ein VTT-Konto, wählt sie **Mit vorhandenem Konto anmelden** und anschließend **Einladung annehmen**. Der Link der lokalen TEST-Instanz ist auf demselben Rechner erreichbar.
6. Klicke als DM in **Kampagne verwalten** auf **Aktualisieren**. Setze unter **Charakterfreigaben** das Häkchen beim passenden Mitglied und Charakter. Der Bogen erscheint danach in dessen Kampagne. Zum Entziehen entfernst du das Häkchen wieder. Gäste können freigegebene Bögen, Karten und Journalthemen lesen.
7. Lege für die erste Szene eine **Begegnung** an, lade bei Bedarf eine **Battle Map** hoch und gib sie frei. Die Gruppe findet die Karte auf der Kampagnenseite und aus dem Charakterbogen heraus.

Die Browseranlage startet mit einer leeren Kampagne und dem Regelstand `legacy`. Für eine Runde mit übernommenen Charakteren, Katalogen und Karten verwende den Importablauf. [Kampagne mit Legacy-Daten](#kampagne-mit-legacy-daten)

## Funktionen im Spiel

### Charakterbogen

Öffne in der Kampagne den Namen des Charakters. Die Abschnitte stehen auch am Smartphone zur Verfügung.

| Bereich | Bedienung |
| --- | --- |
| **Übersicht** | Lies Attribute, Modifikatoren, Fertigkeiten, Rettungswürfe, Basis-Rüstungsklasse und Initiative ab. Mit **Trefferpunkte ändern** kannst du den aktuellen TP-Wert korrigieren. |
| **Inventar** | Öffne **Stapel ändern**, wähle Menge und eine verfügbare Aktion wie **Ausrüsten**, **Ablegen**, **Verbrauchen** oder **Entfernen**. Suche für neue Gegenstände unter **Gegenstand anfragen** im Katalog. Die Spielleitung entscheidet unter **Kampagne verwalten → Offene Gegenstandsanfragen**. Freigegebene Gegenstände erscheinen im Inventar. |
| **Zauber** | Klappe zugeordnete Zauber für ihre Details auf. Die Zuordnungen stammen aus dem Legacy-Import. Bei **Zauberplätze** verbraucht **−** einen Platz des Grads, **+** korrigiert den Verbrauch. Als DM kannst du über **Platzlimits bearbeiten** die Höchstwerte setzen und mit **Klassenwerte verwenden** zurücksetzen. |
| **Aktionen** | Setze temporäre TP, wende Schaden an und füge Zustände hinzu oder entferne sie. Würfle beispielsweise `1d20+3`. Bei **Kurze Rast** kannst du verfügbare Trefferwürfel einsetzen, sofern Klasse und Konstitution hinterlegt sind. Bei mindestens 1 TP kannst du **Lange Rast ausführen**. Sie füllt TP und Zauberplätze, setzt temporäre TP zurück und gibt verbrauchte Trefferwürfel anteilig zurück. |
| **Verlauf** | Sieh nach, wer wann TP, Ausrüstung, Zauberplätze und Zustände geändert sowie gewürfelt oder gerastet hat. Bei einer Konfliktmeldung aus einem anderen Tab prüfe vor dem Speichern den aktuellen Stand. |

### Spielleitung und Begegnungen

- **DM-Dashboard → Gruppe** öffnet die Charaktere und NSCs. Unter **Kampagne** kannst du den Kampagnennamen ändern. **Kampagne verwalten** führt zu Einladungen, Freigaben und Gegenstandsanfragen.
- **DM-Dashboard → Monster** pflegt Monsterwerte, Notizen und Aktionen. **Stammdaten → Gegenstände** bzw. **Zauber** öffnet den jeweiligen Kampagnenkatalog. Suche nach Namen, wähle einen Treffer zur Bearbeitung oder lege einen neuen Eintrag an. In langen Trefferlisten kannst du im Ergebnisbereich scrollen.
- **DM-Dashboard → Begegnungen → Neue Begegnung** legt einen Entwurf an. Füge Charaktere, NSCs und eine oder mehrere Instanzen eines Monsters hinzu. Entferne bei Bedarf Beteiligte aus dem Entwurf. Setze die Initiative von Hand oder nutze **Fehlende Initiative würfeln**. Sobald alle Werte gesetzt sind, klicke **Begegnung starten**.
- **Nächster Zug** wechselt zum nächsten Beteiligten und nach dem letzten zur nächsten Runde. Du kannst im Kampf die TP jeder Monsterinstanz separat speichern und ihre **Monsteraktionen** öffnen. Charakter-TP bearbeitest du über den verlinkten Bogen. Schließe den Kampf über **Begegnung beenden** und **Ende bestätigen** ab.

### Battle Maps

1. Wähle als DM **Battle Maps → Karte anlegen** und lade ein PNG-, JPEG- oder WebP-Bild bis 12 MB hoch. Wähle bei Bedarf **Beteiligte aus Begegnung**, um deren Figuren als Startaufstellung zu übernehmen.
2. Platziere weitere Figuren über **Token hinzufügen**. Ziehe einen Token oder setze seine Koordinaten unter **Tokens**. Dort kannst du ihn auch wieder entfernen. Nutze die Zoomtasten oder das Mausrad für den Maßstab, ziehe eine freie Fläche zum Verschieben und klicke **Ganze Karte anzeigen** zum Einpassen. Unter **Karteneinstellungen** legst du Rastergröße, Ursprung, Anzeige und Ausrichtung am Raster fest.
3. Wähle unter **Tokens** eine Figur aus. Lade bei **Tokenbild** ein Porträt hoch oder ersetze es. Das Bild gilt für dieselbe Figur auf allen Karten der Kampagne. Steht kein Bild zur Verfügung, erscheinen Initialen.
4. Klicke **Karte freigeben**. Die Karte erscheint bei den Kampagnenmitgliedern. Mitspielende können Tokens der ihnen freigegebenen Charaktere bewegen. **Live verbunden** zeigt die aktive Synchronisierung an. Gespeicherte Tokenpositionen erscheinen beim erneuten Öffnen. Mit **Freigabe aufheben** stellst du die Karte wieder auf privat.

### Journal und Sitzungsnotizen

Öffne **Journal → Neues Thema** als Spielleitung. Wähle **Journal** oder **Sitzungsnotizen** und die Sichtbarkeit **Nur Spielleitung** oder **Kampagne**. Öffne das Thema und nutze **Eintrag hinzufügen**. Über **Mit Kampagne teilen** gibst du ein privates Thema frei. Mitspielende können in geteilten Journalthemen schreiben und freigegebene Sitzungsnotizen lesen.

## Bisherige Umsetzung und Infrastruktur

| Stand | Umgesetzt |
| --- | --- |
| **0.1** | Browser-Anmeldung, Kampagnenrollen, Einladungen, Charakterfreigaben, SQLite-Import und Charakterbögen mit gespeicherten TP-Änderungen. |
| **0.2** | Inventar- und Ausrüstungsaktionen, Gegenstandsfreigaben, Zauberplätze, Würfel, Rasten, Zustände, Historie, Journal und Sitzungsnotizen. |
| **0.3** | DM-Dashboard, Schnellanlage von Charakteren und NSCs, Kampagnen- und Katalogpflege, Begegnungen mit separaten Monsterinstanzen und Initiative. |
| **0.4** | Interaktive Karten mit Raster, Zoom, gespeicherten Tokenpositionen, Freigabe und Echtzeitsynchronisierung. Tokenporträts aus Legacy-Bildern und Uploads. |

- **Browser** nutzt React und TypeScript, gebaut mit Vite. PixiJS zeichnet Karten und Tokens.
- **Server** nutzt Python und Flask als modularen Monolithen. Flask liefert die Web-App und die HTTP-API aus. Flask-SocketIO unter gevent meldet Kartenänderungen. Zugriffsprüfungen und Schreibvorgänge laufen serverseitig. Revisionen erkennen konkurrierende Änderungen. `vtt/rules.py` enthält die bisherigen Legacy-Regeln für Würfe, Trefferwürfel und Standard-Zauberplätze.
- **Daten** liegen in PostgreSQL. SQLAlchemy greift darauf zu, Alembic verwaltet Schemaänderungen. Karten und Porträts werden als WebP gespeichert. Der Import liest einen abgeschlossenen SQLite-Snapshot. PostgreSQL hält auch die übernommenen Rohwerte und Zuordnungen für den Abgleich.
- **Lokaler Betrieb** verwendet `127.0.0.1:8080` für die App und `127.0.0.1:55439` für das portable PostgreSQL. `vtt_test` enthält die Spieltestdaten. Automatisierte Integrationstests und Browser-Tests verwenden `vtt_check` und `vtt_browser` mit synthetischen Testdaten. Für neue Entwicklungsumgebungen gibt es einen PostgreSQL-Dienst in `compose.vtt.yaml`. HTTPS mit Caddy auf einem Linux-VPS gehört zur Zielarchitektur. [Entwicklungsumgebung](DEVELOPMENT_SETUP.md) · [Zielarchitektur](TARGET_ARCHITECTURE.md)

## Kampagne mit Legacy-Daten

Für die Übernahme legst du per CLI eine eigene Kampagne mit einem freien Slug an. Das Beispiel verwendet die bereits vorhandene lokale SQLite-Kopie. Ersetze `USERNAME` durch deinen VTT-Benutzernamen. Der Dry Run zeigt die Importbefunde vor der Übernahme.

```powershell
$vttPython = ".\.venv-vtt\Scripts\python.exe"
$vttRunner = ".\.vtt-local\run.py"
& $vttPython -B $vttRunner flask --app vtt vtt create-campaign erste-runde "Erste Runde" --dm USERNAME
& $vttPython -B $vttRunner flask --app vtt vtt import-legacy .\.vtt-local\legacy-snapshot.sqlite --campaign erste-runde --media-root . --dry-run
& $vttPython -B $vttRunner flask --app vtt vtt import-legacy .\.vtt-local\legacy-snapshot.sqlite --campaign erste-runde --media-root .
& $vttPython -B $vttRunner flask --app vtt vtt activate-maps --campaign erste-runde --media-root .
```

Öffne **Erste Runde** nach dem Import im Browser. Prüfe Charakterbögen, Begegnungsentwürfe und Karten und richte Einladungen und Freigaben für die Runde ein. Weitere Befehle zum Import und zur Datensicherung stehen im Entwicklungssetup. [Legacy-Import](DEVELOPMENT_SETUP.md#legacy-import) · [Tests und Wiederherstellung](DEVELOPMENT_SETUP.md#tests-und-wiederherstellung)
