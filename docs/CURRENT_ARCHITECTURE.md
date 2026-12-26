# Bestandsarchitektur

Stand der lokalen Bestandsaufnahme. Quellenverweise beziehen sich auf den Arbeitsbaum. Berücksichtigt wurden 17 eigene Python-Dateien außerhalb von `tests` und zwei Testmodule sowie die eigenen Jinja-Templates, CSS und drei SQL-Skripte. Das Verzeichnis `DND-Assistant Legacy` enthielt lokal keine Dateien. Analyse per Quelltext und lesendem SQLite-Zugriff. Desktop, Server und Tests wurden in dieser Phase aus Rücksicht auf die Schreibpfade nicht gestartet.

## Module und Verantwortlichkeiten

| Datei | Ist-Verhalten und Übernahme |
| --- | --- |
| [main_window.py](../main_window.py) | Tkinter-Einstieg, verknüpft Party, Gegnereditor, Karte, Musik und Websteuerung. Browser-Einstieg als eigener Prozess. |
| [app.py](../app.py) | `WebsiteControl` erstellt Flask und Tkinter-Kontrollfenster, registriert Routen, serialisiert Charaktere, verarbeitet Queue und startet den Server. Login und fachliche Schreibpfade neu anbinden. |
| [app2.py](../app2.py) | Isolierter Flask-Entwurf mit Beispieldaten, `index.html`, `/get_content/<content_type>` und Debug-Einstieg. Kein funktionaler Bestandteil des Desktop-Webservers. |
| [DataManagers.py](../DataManagers.py) | Globale Character-, Enemy-, Map- und Journal-Manager. SQLite-Datenzugriffe, Objektcaches, ID-Vergabe und Map-Aggregat. `JournalManager` bietet Validierung, UTC-Zeit und eine Transaktion für Eintrag plus Themenzeit. |
| [character.py](../character.py) | `Character`, `Enemy`, Angriffe und Journal-Datenobjekte. Koppelt Zustand, Rechenregeln, Darstellung und SQL. Kandidaten für reine Funktionen sind HP-Grenzen, Slot-Grenzen, Münzumrechnung und Würfelparser. |
| [shared_data.py](../shared_data.py) | SQL-Spaltenzuordnungen, Klassen-/Level-Tabellen, `MP_BY_CLASS`, Attributsmodifikator, Zauber-Cache und Tkinter-Formhelfer. Modifikator und geprüfte Referenzdaten extrahieren. |
| [item.py](../item.py) | Item-, Armor- und Weapon-Objekte, SQLite-Katalog und Singleton. Rüstungs- und Waffenberechnung prüfen, Präsentationstexte von numerischen Ergebnissen lösen. |
| [GUI_CharacterInfo.py](../GUI_CharacterInfo.py) | Charakter-Editor, Porträtwahl, Inventar- und Ausrüstungsdialoge, explizites Speichern. |
| [character_overview.py](../character_overview.py) | Partyübersicht, HP-Bedienung und `Save State` für die Gruppe. |
| [OnDemandWindows.py](../OnDemandWindows.py) | Popup-Sammlung für Gegenstände, Beute, Würfel, Werte, Zauber, Overrides, Notizen und Ausrüstung. UI-gebundene Entscheidungen als fachliche Dienste erfassen. |
| [enemy_creation.py](../enemy_creation.py) | Gegnereditor, Auswahl von Porträts, Pflege von Angriffen. Monsterdefinition und Encounter-Instanz trennen. |
| [battle_manager.py](../battle_manager.py) | Phasen, Party- und Gegnerlisten, Initiative-Sortierung und Kampfende. Gleichstand, Teilnehmerzahl und leere Gruppe fachlich definieren. |
| [battle_screen.py](../battle_screen.py) | Kartenbild und Raster im Tkinter-Canvas, klickbasierte Platzierung, Kampfbedienung mit Schadenseingabe, Initiative und manuelle Beute-/XP-Verteilung. `Temp_Coordinate` lebt im Prozess. |
| [map_objects.py](../map_objects.py) | Platzhalter mit Imports. `Map` liegt in `DataManagers.py`. |
| [music_player.py](../music_player.py) | Lokale pygame-Wiedergabe und Tkinter-Bedienung. Kein Kernpfad für das erste Release. |
| [DatabaseTest.py](../DatabaseTest.py) | Manuelles Schreibskript mit DDL und Item-INSERT beim Ausführen oder Importieren. |
| [tester.py](../tester.py) | Separater Tkinter/Pillow-Rasterprototyp mit Kontextmenü. |
| [tests/test_journal.py](../tests/test_journal.py) | Drei unittest-Fälle für Journaltransaktion, Darstellung/Escaping, Zuordnung und Formularschutz. |
| [tests/test_mp_overrides.py](../tests/test_mp_overrides.py) | Drei unittest-Fälle für Slot-Overrides, Validierung und Webanzeige. Globaler Zustand und Arbeitsverzeichnis erschweren Isolation bei gemeinsamer Ausführung. |

## Ablauf und Kopplung

1. `main_window.py` importiert globale UI-Objekte und `app.website`. Globale Manager laden beim Import Stammdaten aus dem relativen Pfad `assets.db`. Journal-Initialisierung führt DDL aus. MP-Override-Zugriffe können ebenfalls DDL ausführen.
2. Start im Tkinter-Kontrollfenster initialisiert eine Queue und startet Flask im Daemon-Thread auf Port 5000 an allen Interfaces. Tkinter leert die Queue per `after`; der Callback schreibt in die im aktuellen Schema fehlende Tabelle `website_log`.
3. Flask und Desktop verwenden dieselben Character-Instanzen über `cm_shared`. Inventar, Ausrüstung, Einkaufslisten und aktuelle Slots ändern sich im Prozess. Die Tkinter-Speicherroutine persistiert ausgewählte Bereiche in getrennten Transaktionen. Teilweise fehlen Datenbank-Schreibpfade, etwa für aktuelle Slots und Kartenkoordinaten.
4. Eine Inventaranfrage ruft direkt aus dem Flask-Pfad `messagebox.askyesno` auf. Die Antwort hängt von einem Desktopdialog und dem GUI-Lifecycle ab. Der Zielablauf benötigt eine persistente Anfrage mit serverseitig geprüfter Entscheidung.

## Flask-Routen und Frontend

| Pfad | Verhalten |
| --- | --- |
| `GET/POST /`, `GET /denied`, `GET /logout` | Form-Login mit statischer Zuordnung, Fehlseite, Logout entfernt nur einen Teil der Sessiondaten. |
| `GET /character` | Jinja-Charakterübersicht mit abgeleiteten Attributen, Skills, HP und Münzen. |
| `POST /stats`, `/bonus`, `/magic`, `/inventory`, `/additem` | HTML-Unterseiten. Die gemeinsame Navigation verbindet die Ansichten. |
| `POST /change_mp` | JSON für Slotänderungen und Anzeigebalken. |
| `POST /equip_item`, `/unequip_item`, `/remove_item` | JSON-Schreibzugriff auf gemeinsame Instanzen und erneute Inventardarstellung. |
| `POST /add_to_shopping_list`, `/remove_from_shopping_list`, `/add_to_inventory` | Einkaufsliste und GUI-abhängige Freigabe. |
| `POST /search_items` | Item-Katalogsuche ohne Anmeldung. |
| `GET/POST /journal` | Themen und Einträge, optional mit Charakter als Autor. Tokenprüfung, Eingabeprüfung und Redirect nach erfolgreichem Schreiben. |

Jinja rendert Eingangsseiten, Inline-JavaScript verarbeitet Fetch-Antworten und baut Listen teilweise über `innerHTML` auf. Gemeinsame Styles liegen in `static/site.css` und `static/navigation.css`. Im Alt-Web fehlen Kartensynchronisation, WebSockets, persistente Benutzer und Kampagnengrenzen.

## Wichtigste fachliche und technische Schulden

- `Character.__init__` liest positionsabhängig. Das aktuelle Schema hat `hp_max` vor `hp_current`, die Zuweisung ist vertauscht. `st_*` steht vor `death_saves_*`, auch dieser Block wird verschoben zugeordnet. Der Import liest benannte Spalten. Vor der Abnahme mit der Spielleitung prüfen, ob der gespeicherte Bestand durch frühere Schreibvorgänge betroffen ist. HP-Ober- und Untergrenzen im aktuellen Rohbestand sind gültig.
- `Character.save_changes_to_databank` schreibt Max-HP über die Basiszuordnung, aber keinen aktuellen HP-Wert. Charakter, Spells und Inventar/Ausrüstung committen getrennt. `save_inventory_to_db` und `Enemy.save_enemy_to_db` committen Löschungen vor dem Wiederaufbau. Migrationsdienste übernehmen typisierte Eingaben und atomare Schreibvorgänge.
- Die AC-Berechnung summiert Beiträge aller ausgerüsteten Rüstungen zur Basis. Diese Legacy-Semantik als Vergleichsfall erfassen und editionsspezifische Rüstung, Schild und alternative AC-Formeln fachlich modellieren.
- Slot-Maxima und Overrides unterscheiden sich von aktuellen Slot-Werten. `shared_data.py` enthält nur eine Teilmenge der Klassen im Slot-Mapping. Pact Magic und Multiclassing benötigen eigene Regeln. Der HP-Würfelparser akzeptiert Präfixe und verwendet bei fehlendem Treffer einen Standardwert. Neue Parser validieren das gesamte Format und begrenzen Würfelzahl und Seiten.
- Item-Anzeigen verwenden teils Namen als Schlüssel. Eine Namenskollision ist im Datenbestand nachweisbar. IDs bleiben in DTOs und UI-Listen die Identität. Gemeinsame Caches, manuelle ID-Vergabe und fehlende Versionsprüfung gefährden parallele Änderungen.
- Sicherheit und Betriebsgrenzen sind in [SECURITY.md](SECURITY.md) beschrieben.
