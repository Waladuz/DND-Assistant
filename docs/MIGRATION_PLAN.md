# Migrationsplan

Ziel ist eine schrittweise Ablösung mit lesender SQLite-Quelle und PostgreSQL als Quelle für neue Web-Schreibvorgänge. Diese Datei beschreibt künftige Arbeiten. Wer welche Kampagne in welches System überführt, wird vor dem jeweiligen Betriebswechsel festgelegt.

## 1. Bestand fixieren und fachlich abnehmen

- Vor dem späteren Import die laufende Anwendung schließen und eine konsistente Kopie als unveränderliche Importquelle ablegen. SQLite-Journal und gegebenenfalls WAL berücksichtigen. Backup-Restore einmal in TEST ausführen. Quelle, Größe, Zeit und Prüfsumme dokumentieren.
- Mit der Spielleitung die Bedeutung von HP, Saving Throws, Skills, AC, Geld und Slot-Overrides anhand mehrerer repräsentativer Charakterbögen abgleichen. Explizit festlegen, wie geladene HP von flüchtigen Desktopwerten abgegrenzt werden. Falls die Runde aktuell im Spiel ist, diesen Zustand vor dem Wechsel separat erfassen.
- Dateien inventarisieren, Referenzen vor Auflösung normalisieren und Dateihashes lokal zuordnen. Quellen- und Lizenzstatus für Texte, Karten, Bilder und Musik protokollieren. Private Texte und Medien aus Beispieldaten und Remote-Artefakten heraushalten.

**Abnahme.** Konsistenter lokaler Snapshot, bekannte fachliche Unterschiede und Rücksicherung auf einer isolierten Datenbank.

## 2. Sicheres Webfundament aufsetzen

- Getrennt startbare Flask App Factory, deklarative Konfiguration, SQLAlchemy-Session-Lifecycle, Alembic-Baseline und React/Vite-Grundgerüst einrichten. PostgreSQL in TEST aus leerer Datenbank aufbauen.
- Benutzer, widerrufbare Sessions, Kampagnen, Mitgliedschaften, begrenzte Einladungen und Charakterfreigaben modellieren. Ersten Admin per einmaligem lokalen Vorgang anlegen. Neue Passwörter setzen und Zuordnungen fachlich bestätigen.
- Gemeinsame Autorisierungsfunktion für Ressourcen und Aktionen einführen. API-Fehler, Request-IDs, Auditdaten und Test-Fixtures definieren.

**Abnahme.** Konto kann sich anmelden, Einladung einmal einlösen und sich abmelden. Negative Tests prüfen Kampagnentrennung, Rollen, Sessionwiderruf und CSRF.

## 3. Wiederholbaren Import bauen

- Einen separaten Importbefehl mit Dry Run und Importlauf-ID implementieren. Snapshot ausschließlich lesend öffnen. Quellzeilen inklusive NULL, Datentyp und zur Identifikation benötigter Quell-ID bzw. Zeilenposition in geschütztes Staging übernehmen. Eindeutigkeit über Quellmanifest und Laufkennung absichern.
- Für Kernobjekte `legacy_source`, `legacy_table` und typisierte `legacy_key` den Ziel-IDs nachvollziehbar zuordnen. Stammdaten zuerst, danach abhängige Zeilen. Eine Legacy-Kampagne ist für den ersten Testimport die explizite Zielzuordnung.
- Blank-ID, verwaiste Angriffe und Karten-Gegner, ungeklärte Itemtypen, Geldkonflikte und fehlende Medien als Befunde mit Schwere und Auflösungsstatus erfassen. Bestätigte Ableitungen reproduzierbar anwenden. Bevor live geschaltet wird, jede blockierende Ausnahme auflösen oder vom DM für die betreffende Funktion freigeben lassen.
- Den Snapshot vollständig in Staging erhalten. Für Release 0.1 aktive Modelle für Charaktere, Inventar, Ausrüstung, Zauber, Charakter-Zauber und Slot-Overrides aufbauen. Andere Daten bleiben für nachfolgende Releases importierbar. Slot-Verbrauch und Koordinaten haben keine Quelle im Snapshot und werden bei ihrer Einführung explizit initialisiert.
- Den Import in einem isolierten Ziel prüfen, mit transaktionaler Aktivierung. Wiederholung desselben unveränderten Snapshots erzeugt keine Duplikate. Erneute Live-Übernahme eines geänderten Snapshots erfordert einen neuen Lauf mit expliziter Konflikt- und Aktivierungsentscheidung.

**Abnahme.** Für den analysierten Stand sind 1.083 Rohzeilen über 14 Tabellen nachweisbar. Ein neuer Snapshot erhält eigene Sollzahlen. Abgleich pro Tabelle, nach Storage-Klasse und Schlüssel, nullgenaue Übernahme sowie Stichproben zu HP, Saves, Inventarmengen und Zaubern. Zieltabellen erfüllen ihre Constraints und der Prüflauf weist jede Restzeile aus.

## 4. Ersten vertikalen Schnitt liefern

- DM wählt die Kampagne, lädt Spieler ein und ordnet freigegebene Charaktere zu. Spieler öffnen auf Smartphone oder Desktop ihre freigegebenen Bögen mit Attributen, Skills, Saving Throws, HP, Inventar, Ausrüstung und Zauberliste. Für unbestätigte abgeleitete Werte die Datenherkunft sichtbar machen.
- Eine HP-Änderung für berechtigte Nutzer inklusive serverseitigem Wertebereich, Revision und Audit-Historie umsetzen. Konflikte zwischen zwei Tabs als kontrollierte Ablehnung behandeln. Fachliche Felder an den Client entsprechend Berechtigung und View liefern.
- Release 0.1 in privatem TEST mit synthetischen Konten und lokal importierten Inhalten prüfen. Dazu Browserabnahme auf Smartphone und Desktop, Tests für Kampagnengrenzen, fehlende Berechtigung, Konflikte, persistente Änderung nach Neustart und Abgleich mit dem genehmigten Legacy-Stand.

**Abnahme.** DM und Spieler spielen den vollständigen Ablauf vom Einladen bis zur persistierten HP-Änderung durch. Ein Test mit bis zu zehn Sitzungen sowie die Wiederherstellung aus dem TEST-Backup sind dokumentiert.

## 5. Spielbetrieb in funktionsbezogenen Schritten umstellen

- Charakteraktionen und Journal nachziehen. Ausrüstung und Mengenänderungen zusammen versionieren. Inventaranfragen als persistente DM-Entscheidung modellieren. Bei Zaubern Maxima, Overrides und Verbrauch getrennt speichern. Danach Encounter und Karte gemäß [Roadmap](ROADMAP.md) ausbauen.
- Für jeden produktiven Wechsel Schreibverantwortung pro Bestand eindeutig auf ein System legen. Altbestand kurz einfrieren, finalen Import wiederholen und Ergebnis mit der Spielleitung validieren. Nach Freigabe den übernommenen Bereich im Altsystem nur als Referenz betreiben. Ein Paralleltest erfolgt über Kopien.
- Vor Freigabe bei Fehlern auf alten Desktopbetrieb mit unverändertem Snapshot zurückfallen. Nach produktiven Web-Schreibvorgängen zunächst weitere Änderungen kurz anhalten und das Websystem aus dem PostgreSQL-Backup wiederherstellen oder korrigieren. Ein Wechsel zurück zum Desktop benötigt einen kontrollierten Abgleich aller seit Umschaltung akzeptierten Web-Änderungen.
- Legacy-Anwendung erst nach erfolgreicher Browserabnahme der jeweiligen DM- und Spielerabläufe abkündigen. Historische Dateien und Importberichte lokal geschützt archivieren.

Zum Betriebswechsel gehören isolierte TEST-/PROD-Konfiguration, TLS, Daten- und Medienbackup, getestete Wiederherstellung und eine dokumentierte Berechtigungsmatrix. Technische Abnahmekriterien stehen in [SECURITY.md](SECURITY.md).
