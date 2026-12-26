# Projektkontext für Codex

DND-Assistant ist eine bestehende Python-Anwendung für eine private D&D-Gruppe. Tkinter ist der heutige DM-Client. Die eingebettete Flask-Anwendung stellt Spielerfunktionen bereit. Die Gruppe umfasst etwa 5 bis 10 gleichzeitige Nutzer. Der Zielzustand ist ein vollständig browserbasiertes VTT.

## Orientierung

- [Projekt und Umfang](docs/PROJECT_OVERVIEW.md)
- [Bestandsarchitektur](docs/CURRENT_ARCHITECTURE.md)
- [Zielarchitektur](docs/TARGET_ARCHITECTURE.md)
- [Datenbank und Importbefunde](docs/DATABASE_ANALYSIS.md)
- [Migrationsplan](docs/MIGRATION_PLAN.md) und [Roadmap](docs/ROADMAP.md)
- [Sicherheit](docs/SECURITY.md) und [Entwicklungsumgebung](docs/DEVELOPMENT_SETUP.md)

Die Webanwendung startet mit `python -m vtt`. Der lokale Prozess bedient HTTP und WebSocket über Flask-SocketIO unter gevent. Der Python-Webcode liegt in `vtt`, das React-Frontend in `web`, die PostgreSQL-Migrationen in `vtt_migrations` und die Integrationstests in `tests_vtt`. Die alte `app.py` gehört zur Desktop-Anwendung.

## Arbeitsregeln

- Dokumentation und Projektkommunikation erfolgen auf Deutsch. Quellcode, Variablennamen, neue Tabellennamen und technische Bezeichner sind Englisch. Bestehende Bezeichner bei Analysen und im Import exakt referenzieren.
- Den aktuellen Arbeitsauftrag als Freigaberahmen verwenden. Die initiale Bestandsaufnahme ist eine reine Dokumentationsphase. Änderungen am Altcode, Datenmigrationen, Installationen und Releases erfolgen in gesondert beauftragten Phasen.
- Vor Änderungen Git-Status lesen und bestehende Nutzeränderungen respektieren. Bei Quellcodeanalysen `venv`, `.git`, `__pycache__` und Fremdbibliotheken ausschließen.
- `assets.db`, Backups, Medien und persönliche Inhalte lokal halten. SQLite für Analysen mit `mode=ro` und `PRAGMA query_only=ON` öffnen. Altmodule können schon beim Import Dateien öffnen und DDL ausführen. Für Tests synthetische Fixtures oder ausdrücklich freigegebene isolierte Kopien verwenden.
- Zugangsdaten, Signaturschlüssel, Sessions und Einladungen gehören weder in Git noch in Protokolle oder Berichte. Für neue Konten separate Zugangsdaten vergeben. Vorhandene Secrets bei einer Migration auslassen.
- Den Zielcode als modularen Monolithen entwickeln. HTTP und Socket.IO sind Adapter. Anwendungsdienste teilen Autorisierungsregeln, Transaktionen und Domänenlogik. Regeln bleiben ohne UI und Datenbank testbar.
- Jede Aktion serverseitig anhand von Benutzer, Kampagne, Rolle und Ressource prüfen. Clientseitige Filterung oder Sichtbarkeit dient der Bedienung. Für Spieler getrennte Datenprojektionen erzeugen.
- Importregeln und Alembic-Migrationen versionieren. Rohwerte, Quell-IDs und ungeklärte Zeilen erhalten. Normalisierung, Ausnahmen und Zuordnungen nachvollziehbar protokollieren.
- Mehrere Tabs und Wiederholungen berücksichtigen. Kritische Änderungen atomar schreiben. Konkurrierende Änderungen testen. Test- und Produktionsdaten, Konfiguration und Zugangsdaten getrennt halten.
- Responsive Spieleroberfläche zuerst für Smartphone entwerfen, DM-Arbeitsplätze für Desktop. Regeledition pro Kampagne festlegen und veröffentlichte Regeldaten unveränderlich versionieren.
