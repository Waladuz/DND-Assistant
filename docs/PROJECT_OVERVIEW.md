# Projektüberblick

DND-Assistant unterstützt die Spielleitung einer privaten D&D-Runde. Die Python-Anwendung enthält Charaktermasken, Gegner und Angriffe, Ausrüstung, Zaubersprüche, Karten, Initiative, Beuteverteilung und interne Musiksteuerung. Spieler greifen über eine einfache Flask-Oberfläche auf eigene Charaktere und ein gemeinsames Journal zu. Als Zielgröße gelten 5 bis 10 gleichzeitige Nutzer.

## Bestand und Ziel

| Bereich | Heute | Ziel |
| --- | --- | --- |
| Identität | Konten und Charakterzuordnung im Flask-Quellcode | Benutzer, Einladungen, Kampagnenmitgliedschaft, Charakterfreigaben |
| Charaktere | Tkinter-Editor und Jinja-Spieleransicht, teilweise flüchtiger Spielzustand | Responsiver Charakterbogen mit HP, temporären HP, AC, Skills, Saving Throws, Ausrüstung, Spell Slots, Statusbedingungen, Würfen, Rasten und Historie |
| Regeln | In Python eingebettete Klassenboni und Slot-Tabellen, SQLite-Zauberkatalog, manuelle Eingaben | Versionierte Regelpakete für 2024 und ältere Editionen, Homebrew, Klassen und Subklassen, Multiclassing, geführtes Level-up mit Prüfung, Vorschlägen, Erklärungen und Undo |
| Spielleitung | Desktop-Fenster für Charaktere, Gegner und Kartenbetrieb | DM-Dashboard, parallele Tabs, Schnellanlage, Monsterverwaltung, Encounter Builder, Initiative, Karteneditor, Kampagnen, Session Notes und Stammdaten |
| Karte | Lokaler Tkinter-Canvas, Kartenbilder und Begegnungsvorlagen | Separat autorisierte DM-/Spieleransichten mit Echtzeit, Zoom, Pan, Raster, persistenten Tokenpositionen, Fog, Sicht, Licht, Wänden, Türen und Tiles |

Die vorhandene Datenbank ist die fachliche Quelle für den Erstimport. Git und eine lokale Backup-Datei enthalten andere Stände. Bei der Übernahme bleiben Originalwerte und Herkunft nachvollziehbar. Legacy-Regeln erhalten eine eigene Kennzeichnung bis eine Edition für einzelne Inhalte belegt ist. Kampagnen bleiben bei ihrer gewählten Regelversion, bis die Spielleitung eine Umstellung freigibt.

## Erster Meilenstein

**Release 0.1 – Sichere Spieleransicht mit HP-Änderung.** Zwei Rollen im praktischen Einsatz: DM und PLAYER. Die Berechtigungsstruktur berücksichtigt ADMIN und SPECTATOR bereits. Einladungen, Zuordnung und ein responsiver Charakterbogen werden an einer importierten Testkampagne erprobt. Eine persistente, auditierbare HP-Änderung liefert den ersten vollständigen Schreibpfad mit Konflikterkennung. Inventar und Zauber werden zunächst gelesen. Der Release-Kandidat läuft in einer privaten TEST-Umgebung.

Bestandsbelege und technische Grenzen stehen in der [Bestandsarchitektur](CURRENT_ARCHITECTURE.md) und der [Datenbankanalyse](DATABASE_ANALYSIS.md). Der [Migrationsplan](MIGRATION_PLAN.md) beschreibt Abnahme, Datenübergabe und späteren Betriebswechsel.
