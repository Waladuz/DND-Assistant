# Datenbankanalyse

## Methode und Umfang

Geprüft wurde die lokale Arbeitsdatei `assets.db` (1.204.224 Byte) mit Python 3.12.3 und SQLite 3.45.1. Die Verbindung verwendete `mode=ro` und `PRAGMA query_only=ON`. Untersucht wurden Schema, SQLite-Speicherklassen, Zeilenzahlen, deklarierte und fachlich abgeleitete Beziehungen, Schlüssel, Wertebereiche und Dateiverweise. `assets.db_backup` hat dieselbe Größe und eine andere Prüfsumme. Der Inhalt des Backups war kein Teil der Bestandsauswertung. Der Git-Status hatte bereits Änderungen an der Arbeitsdatenbank.

- `integrity_check` meldet `ok`, `foreign_key_check` liefert 0 Zeilen. Nur 3 Fremdschlüssel sind deklariert.
- `foreign_keys` meldete in der geöffneten Verbindung `0`. Fremdschlüsselprüfung ist verbindungslokal. Die beobachteten Legacy-Verbindungen setzen sie nicht durchgehend explizit.
- `journal_mode=delete`, `user_version=0`, 14 Tabellen mit 1.083 Zeilen, zwei explizite Indizes, keine Views oder Trigger. Die Tabelle `website_log`, in die Flask schreibt, fehlt.
- PK steht für deklarierten Primärschlüssel. Ein Stern hinter einem Spaltennamen bezeichnet ein explizites `NOT NULL`. SQLite-Speicherklassen können von der Spaltendeklaration abweichen.

## Tabellen und Spalten

| Tabelle | Zeilen | Deklarierte Spalten |
| --- | ---: | --- |
| `character` | 5 | INTEGER: `id*` (PK), `base_lvl`, `base_exp`, `base_initiative`, `base_speed`, `att_strength*`, `att_dexterity*`, `att_constitution*`, `att_intelligence*`, `att_wisdom*`, `att_charisma*`, `sk_acrobatics*`, `sk_animal*`, `sk_arcana*`, `sk_athletics*`, `sk_deception*`, `sk_history*`, `sk_insight*`, `sk_intimidation*`, `sk_investigation*`, `sk_medicine*`, `sk_nature*`, `sk_perception*`, `sk_performance*`, `sk_persuasion*`, `sk_religion*`, `sk_sleight*`, `sk_stealth*`, `sk_survival*`, `st_strength`, `st_dexterity`, `st_constitution`, `st_intelligence`, `st_wisdom`, `st_charisma`, `death_saves_success`, `death_saves_failures`, `passive_wisdom`, `hp_max`, `hp_current`, `base_ac*`, `money`. TEXT: `base_name`, `base_race`, `base_class`, `base_background`, `base_allignment`, `lore_personality`, `lore_ideals`, `lore_bonds`, `lore_flaws`, `player`, `portrait_id`, `level_up_notes`. |
| `character_spells` | 51 | INTEGER: `character_id*`, `magic_id*`. |
| `enemies` | 40 | INTEGER: `enemy_id*`, `speed`, `ac`, `xp`, `att_strength`, `att_dexterity`, `att_constitution`, `att_intelligence`, `att_wisdom`, `att_charisma`, `sk_acrobatics`, `sk_animal_handling`, `sk_arcana`, `sk_athletics`, `sk_deception`, `sk_history`, `sk_insight`, `sk_intimidation`, `sk_investigation`, `sk_medicine`, `sk_nature`, `sk_perception`, `sk_performance`, `sk_persuasion`, `sk_religion`, `sk_soh`, `sk_stealth`, `sk_survival`. TEXT: `name`, `alignment`, `weight_class`, `hp`, `info_ability`, `info_dam_imm`, `info_con_imm`, `info_senses`, `info_languages`, `portrait_id`. |
| `enemy_attacks` | 84 | INTEGER: `enemy_id*`, `attack_id*`. TEXT: `attack_name`, `attack_description`. |
| `equipment` | 12 | INTEGER: `player_id`, `item_id`. |
| `inventory` | 113 | INTEGER: `characterId`, `itemId`, `isEquipped`, `amount`. |
| `items` | 212 | INTEGER: `id*` (PK), `baseValue`, `weight`. REAL: `type`. TEXT: `name`, `special_key`, `flavor_text`, `armor_type`, `armor_ac`, `armor_dexmod`, `armor_strength`, `armor_stealth`, `wep_type`, `wep_dam_dice`, `wep_dam_type`, `wep_properties`, `wep_range_min`, `wep_range_max`, `wep_range_thrown`, `wep_range_loading`, `wep_prop_weightclass`, `wep_prop_twohands`, `wep_prop_finesse`, `wep_prop_versatile`, `wep_prop_reach`. |
| `journalItems` | 9 | INTEGER: `ID` (PK), `CharaID`, `journalTopicID*`. TEXT: `Text*`, `CreationDate*`. |
| `journalTopics` | 3 | INTEGER: `ID` (PK). TEXT: `Name*`, `CreationDate*`, `ChangeDate*`. |
| `map_enemies` | 19 | INTEGER: `map_id`, `creature_id`, `ind_id`, `hp`. TEXT: `ind_name`. |
| `map_loot` | 10 | INTEGER: `map_id*`, `item_id*`. |
| `maps` | 4 | INTEGER: `map_id`, `grid_interval`, `map_money_loot`. TEXT: `image_name`, `map_name`. |
| `mp_overrides` | 2 | INTEGER: `character_id` (PK), `level_1*`, `level_2*`, `level_3*`, `level_4*`, `level_5*`, `level_6*`, `level_7*`, `level_8*`, `level_9*`. |
| `spells` | 519 | INTEGER: `id`, `Level`. TEXT: `Name`, `School`, `Casting Time`, `Duration`, `Range`, `Area`, `Attack`, `Save`, `Damage/Effect`, `Ritual`, `Concentration`, `field13`, `Verbal`, `Somatic`, `Material`, `Material*`, `Details`. Das Sternchen in `Material*` ist Teil des Namens. |

`journalItems_topic_date` indiziert `journalTopicID, CreationDate, ID`. `journalTopics_changed` indiziert `ChangeDate DESC, ID DESC`. CHECK-Constraints begrenzen getrimmte Journaltexte und Themennamen auf 1 bis 20.000 beziehungsweise 1 bis 200 Zeichen und verlangen nichtnegative Override-Werte. Die Sortierung von Datumsfeldern beruht auf TEXT. Der Journal-Code erzeugt UTC-Zeitstempel. Beim Import jedes Datumsformat und jede Zeitzone prüfen.

## Referenzen

Zählung per `NOT EXISTS` bei gefülltem Kindschlüssel. Der leere Text in `maps.map_id` ist ein gespeicherter Wert.

| Kindspalte | Elternspalte | Deklariert | Ohne Ziel |
| --- | --- | --- | ---: |
| `character_spells.character_id` | `character.id` | Nein | 0 |
| `character_spells.magic_id` | `spells.id` | Nein | 0 |
| `inventory.characterId` | `character.id` | Nein | 0 |
| `inventory.itemId` | `items.id` | Nein | 0 |
| `equipment.player_id` | `character.id` | Nein | 0 |
| `equipment.item_id` | `items.id` | Nein | 0 |
| `enemy_attacks.enemy_id` | `enemies.enemy_id` | Nein | 2 |
| `map_enemies.map_id` | `maps.map_id` | Nein | 7 |
| `map_enemies.creature_id` | `enemies.enemy_id` | Nein | 5 |
| `map_loot.map_id` | `maps.map_id` | Nein | 0 |
| `map_loot.item_id` | `items.id` | Nein | 0 |
| `journalItems.CharaID` | `character.id` | Ja, optional | 0 |
| `journalItems.journalTopicID` | `journalTopics.ID` | Ja | 0 |
| `mp_overrides.character_id` | `character.id` | Ja | 0 |

Alle geprüften Kindschlüssel sind im Snapshot gefüllt. Drei `map_enemies`-Zeilen treffen beide Fehlerbedingungen. Insgesamt fehlen einer oder beide Eltern bei 9 Karten-Gegner-Zeilen. Die übrigen 10 haben beide Eltern im Bestand. `inventory`, `equipment`, `character_spells`, `enemy_attacks`, `map_enemies` und `map_loot` besitzen keine deklarierten zusammengesetzten Schlüssel. Die Kombinationen aus den jeweiligen Referenzen, bei Angriffen `enemy_id, attack_id` und Karteninstanzen `map_id, ind_id`, zeigten keine Dubletten. Auch `enemies.enemy_id`, `spells.id` und `maps.map_id` waren jeweils eindeutig.

## Qualität und Importentscheidungen

| Beobachtung | Auswirkung auf die Migration |
| --- | --- |
| `maps.map_id` enthält drei Integer und einmal Leertext. | Quelltyp und Quellwert bewahren, Ziel-ID mit Mapping vergeben. Zugehörigkeit von Karteninstanzen fachlich klären. |
| Zwei Angriffe und neun Karten-Gegner-Zeilen sind verwaist. | Rohdaten und Beziehungskontext im Importlauf erhalten. Im aktiven VTT erst nach Auflösung oder explizit freigegebener Ausnahme verwenden. |
| `items.type` hat 212 TEXT-Werte trotz REAL-Deklaration. Davon 3 leer, 15 armor, 39 weapon, 124 replenishable, 31 tool. | Typ als kontrollierten Textcode modellieren und leere Werte zur Prüfung markieren. Die 12 Equipment-Zeilen verweisen auf Waffen oder Rüstung. |
| `items.baseValue` enthält 194 Integer und 18 Textwerte. `weight` enthält 200 Integer, 9 Real und 3 Textwerte. | Rohwerte übernehmen. Erst nach geprüfter Einheiten- und Formatregel in numerische Werte überführen. |
| Eine Gruppe von zwei Items teilt sich nach Trim und Kleinschreibung einen Namen. `special_key` und `wep_properties` sind durchgehend NULL. | IDs als Schlüssel beibehalten, Namen nicht als Unique Constraint verwenden. NULL getrennt von Leertext abbilden. |
| Alle 113 `isEquipped`-Werte sind NULL, ein Inventarbestand hat Menge 0, keiner ist negativ. | `equipment` als separate Quelle übernehmen. Nullbestand im Staging dokumentieren und für das aktive Modell fachlich behandeln. |
| Bei allen 5 Charakteren weicht `character.money` vom inventarbasierten Kupferwert ab. | Beide Werte erhalten und pro Kampagne eine autoritative Lesart freigeben. Die Flask-Anzeige verwendet Münzen aus dem Inventar. Keine Summierung beider Quellen. |
| Alle 4 Kartenbilder und 5 Charakterporträts sind gemäß Codekonvention vorhanden. Bei 11 von 40 Gegnerreferenzen fehlt die exakt referenzierte Datei unter `enemy`. | Referenz, Dateihash und ggf. lizenzierten Ersatz erfassen. Bei fehlender Datei einen neutralen Platzhalter anbieten. |
| Keine leeren Namen in `character`, `items` und `spells`. Geprüfte Charakterlevel 1–20, Spell-Level 0–9, Charakter-HP und Kartenraster ohne Bereichsausreißer. `mp_overrides` enthält Werte 0–4. | Constraints für bestätigte Fachbereiche einführen. Den positionsabhängigen HP-/Saving-Throw-Fehler im Altcode getrennt vom Rohbefund behandeln. |
| `spells.field13` ist 20-mal befüllt. Zauberversion und Lizenzprovenienz fehlen im Schema. | Feld und Quellenstand erhalten. Zuordnung zu Edition und Freigabe zur Verteilung gesondert klären. |

Die drei SQL-Dateien behandeln Münzkonsolidierung, Journal und Slot-Overrides. Kanonische Münz-IDs sind vorhanden, die drei vorgesehenen Alt-IDs fehlen. Das belegt den beobachteten Zustand, lässt den Ausführungszeitpunkt offen. Aktuelle Slot-Verbräuche, Tokenkoordinaten, Sitzungskonten und offene Einkaufslisten haben im geprüften Schema keine persistente Quelle.

Eine lokale Wiederholung kann Schema und Speicherklassen mit `PRAGMA table_info`, `PRAGMA foreign_key_list` und `GROUP BY typeof(column)` erfassen. Für die spätere Abnahme pro Quelltabelle den Rohimport vollständig zählen und jede Zeile auf aktives Objekt, transparente Aggregation oder dokumentierte Ausnahme zurückführen.
