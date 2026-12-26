# Zielarchitektur

## Struktur

Ein modularer Monolith mit statischem Browser-Frontend und einem Python-Backend passt zur erwarteten privaten Last. Module führen ihre eigenen fachlichen Operationen aus und teilen Transaktionen über explizite Anwendungsdienste. Ein möglicher Schnitt ist `identity`, `campaigns`, `characters`, `catalog`, `rules`, `journal`, `encounters`, `maps` und `assets`. Eine Flask App Factory lässt HTTP- und Socket.IO-Adapter unabhängig von Tkinter starten.

```mermaid
flowchart LR
    Browser["React und PixiJS"]
    Proxy["Caddy"]
    Transport["Flask HTTP und später Socket.IO"]
    UseCases["Anwendungsdienste und Berechtigungen"]
    Rules["Rules Engine"]
    Persistence["SQLAlchemy und PostgreSQL"]
    Media["Geschützter Medienzugriff"]
    Browser --> Proxy --> Transport --> UseCases
    UseCases --> Rules
    UseCases --> Persistence
    UseCases --> Media
```

- Unter `/api/v1` liefert HTTP typisierte JSON-Daten und berechtigungsabhängige Projektionen. Stabile IDs, strukturierte Fehler und ein überprüfbarer API-Vertrag begrenzen Kopplung zwischen Python und TypeScript.
- Schreibbefehle lesen und prüfen den aktuellen Zustand innerhalb einer Transaktion. Kritische Aggregate tragen eine Revision. Ein stale write liefert `409 Conflict` und ermöglicht Neuladen und erneute Eingabe. Wiederholbare Befehle mit fachlichen Nebenwirkungen erhalten einen Idempotenzschlüssel.
- PostgreSQL setzt Foreign Keys, projektbezogene Eindeutigkeit und fachlich sinnvolle CHECK-Constraints durch. Kampagnenbezogene Kinder referenzieren Eltern mit passendem Kampagnenkontext. Indizes orientieren sich an Filtern für Kampagne, Charakter, Karte und Mitgliedschaft. SQLAlchemy-Session pro Request oder Kommando, Alembic für Schemaänderungen.
- Globale Administratorrechte betreffen den Betrieb. Fachlicher Zugriff ergibt sich aus Kampagnenmitgliedschaft, Rolle und Freigabe der Ressource. Ein Benutzer kann mehrere Charaktere kontrollieren, und ein Charakter kann bewusst mehreren Nutzern freigegeben werden.
- Kleine Datenbanktransaktionen enthalten Zustandsänderung und Audit-Eintrag gemeinsam. Echtzeitnachrichten werden nach erfolgreichem Commit gesendet. Ein vollständiger berechtigter Snapshot plus Revision fängt Verbindungsabbrüche und verpasste Events ab.

## Stackentscheidung

| Vorschlag | Bewertung |
| --- | --- |
| Flask | Beibehalten. Das Team kann HTTP- und Domainlogik schrittweise aus dem Altprojekt übernehmen. Validierung, App Factory und Session-Lifecycle müssen ausdrücklich entworfen werden. |
| SQLAlchemy + Alembic | Beibehalten. Lesbare ORM-Grenzen, DB-Constraints und überprüfte Migrationen. Datenimporte als eigene wiederholbare Befehle, mit getrenntem Roh- und Zielmodell. |
| PostgreSQL | Für neue Persistenz ab Release 0.1. Seine Transaktionen und Constraints helfen bei mehreren Tabs und bei Importen. Für eine private Runde wäre SQLite technisch plausibel, würde aber Entwicklungsumgebung und vorgesehenes Produktionsschema auseinanderziehen. SQLite bleibt die lesende Importquelle. |
| React, TypeScript, Vite | Ab dem ersten vertikalen Schnitt. Mehr Aufbauarbeit als Jinja, dafür ein gemeinsames Komponentenmodell für responsive Bögen sowie komplexe DM- und Kartenansichten. Vite-Devserver lokal, im Betrieb gebaute Dateien unter derselben Origin wie die API. |
| Flask-SocketIO | Ab dem Karten-Schnitt. Der Client braucht das Socket.IO-Protokoll. Zunächst ein App-Prozess mit einem unter Linux getesteten Server und passendem Socket.IO-Async-Modus. Polling, Upgrade, Reconnect, Proxy und Last in TEST prüfen. |
| PixiJS | Für Kartenansicht und Interaktion. Der Server bleibt zuständig für Koordinaten, Regeln und Sicht. Für Formulare und Text normale HTML-Komponenten nutzen. |
| Docker Compose, Caddy | Compose für reproduzierbare Dienste und getrennte Projekte. Caddy als HTTPS-Einstieg und Reverse Proxy auf Linux. Für lokale Entwicklung ist direktes Python/Node mit separatem PostgreSQL ebenfalls möglich. |
| Redis | Zurückstellen. Ein Einsatz ist bei mehreren App-Prozessen, die Echtzeit-Events koordinieren müssen, oder nachgewiesenem Bedarf sinnvoll. PostgreSQL bleibt fachliche Quelle. |

## Regeln und Modell

Versionierte `ruleset_version` und Inhaltsversionen speichern Edition, Quellenreferenz, Lizenz und maschinenlesbare Regeln. Klassen, Subklassen, Feats, Features und Spells sind stabile fachliche Entitäten mit Versionen. Homebrew wird pro Kampagne als eigene Quelle oder Erweiterung eingebunden. Für Übernahme den Rohstand als Legacy-Paket kennzeichnen. `2014` und `2024` erhalten getrennte, getestete Regelpakete.

Die Rules Engine erhält einen Charakter-Snapshot, fixierte Inhaltsversionen und Spielerentscheidungen. Sie liefert gültige Optionen, strukturierte Gründe für abgelehnte Entscheidungen und einen Berechnungspfad mit Eingabe, Regelreferenz, Modifikatoren und Ergebnis. Enthalten sind Voraussetzungen, Skill- und Feature-Auswahl, Slot-Fortschritt und unterschiedliche Zauberressourcen. Mehrklassenfortschritt und manuelle Overrides sind explizite Eingaben.

Ein Level-up erzeugt zuerst einen Entwurf. Beim Anwenden werden Revision und Voraussetzungen erneut geprüft und Entscheidung plus Vorher-/Nachher-Daten gespeichert. Undo ist ein neuer berechtigter, auditierter Vorgang. Falls spätere Änderungen auf dem Level-up aufbauen, verlangt die Rücknahme eine fachliche Auflösung. Dieselben Regeln dienen Vorschau und Speicherung.

## Karten, Sicht und Echtzeit

- Eine Karte hat Bildreferenz, Rasterursprung, Zellgröße, Maßstab und Version. Tokenpositionen liegen in Kartenkoordinaten. Zoom und Pan sind lokale Kameraparameter. Wände und Türen sind geometrische Segmente mit Zuständen. Lichtquellen und Sichtreichweiten sind eigene Daten.
- Eine Bewegung enthält Karten-/Token-ID, Ziel und Revision. Der Server prüft angemeldeten Benutzer, Kampagne, Tokenkontrolle, Grenzen sowie später Wand-/Türregeln. Offizielle Position und Revision werden persistiert. Der Client kann Vorschau rendern und korrigiert sich anhand der Serverantwort.
- DM- und Spielerprojektionen liefern verschiedene Felder und Objekte. Für Spieler entstehen aktuelle Sicht und entdecktes Gebiet aus autorisierter Sichtgeometrie. Persistenz pro Kampagne, Kartenstand und Sichtsubjekt. Gemeinsames Sichtwissen ist eine explizite Kampagnenoption. Änderungen durch Türen, Licht, Tokens und Berechtigungen invalidieren die betroffenen Projektionen.
- Frühe Karten verwenden Bild und Raster für freigegebene Inhalte. Bei Fog of War dürfen Bilddaten verdeckter Bereiche den Client nur gemäß definierter Sichtpolitik erreichen. Private Kacheln oder serverseitig zugeschnittene bzw. maskierte Rasterdaten begrenzen Bildlecks. Vollständige Quellen und gegnerische Zustände verbleiben im privaten Speicher. Erst ein eigener Test auf Datenlecks erlaubt die Freigabe privater Karten.
- Große Karten verwenden eine Bildpyramide mit Kacheln nach Zoomstufe und sichtbarem Ausschnitt. Bildkoordinaten und Geometrie bleiben vom Tile-Index unabhängig. Reconnect lädt autorisierten Snapshot, danach revisionsgebundene Deltas. Bei einer Lücke wird neu synchronisiert.
