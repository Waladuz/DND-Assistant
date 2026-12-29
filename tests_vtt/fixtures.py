import sqlite3
from contextlib import closing
from pathlib import Path


def create_legacy_fixture(path: Path) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE character (
                id INTEGER PRIMARY KEY, base_name TEXT, base_lvl INTEGER, base_race TEXT, base_class TEXT,
                base_ac INTEGER, base_initiative INTEGER, base_speed INTEGER, base_exp INTEGER,
                base_background TEXT, att_strength INTEGER, att_dexterity INTEGER, att_constitution INTEGER,
                sk_acrobatics INTEGER, st_strength INTEGER, death_saves_success INTEGER,
                hp_max INTEGER, hp_current INTEGER, level_up_notes TEXT, money INTEGER, portrait_id TEXT
            );
            INSERT INTO character VALUES
              (1, 'Ilyra Mooswacht', 4, 'Elf', 'Waldläuferin', 13, 3, 30, 1700,
               'Kundschafterin', 9, 17, 14, 5, 2, 0, 20, 12, 'Private fixture notes', 9, '007'),
              (2, 'Rowan Kieselgrund', 6, 'Zwerg', 'Wizard (Bladesinger)', 11, 0, 25, 800,
               'Gelehrter', 12, 10, 10, 0, 1, 0, 14, 5, NULL, 0, NULL);
            CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT, type REAL, baseValue INTEGER, weight INTEGER,
                                wep_type TEXT, wep_dam_dice TEXT);
            INSERT INTO items VALUES (1, 'Wanderstab', 'weapon', 10, 2, 'melee', '1d6'),
                                     (2, 'Proviant', 'replenishable', '2 sp', 0.5, NULL, NULL);
            CREATE TABLE inventory (characterId INTEGER, itemId INTEGER, isEquipped INTEGER, amount INTEGER);
            INSERT INTO inventory VALUES (1, 2, NULL, 3), (2, 2, NULL, 0);
            CREATE TABLE equipment (player_id INTEGER, item_id INTEGER);
            INSERT INTO equipment VALUES (1, 1);
            CREATE TABLE spells (id INTEGER, Name TEXT, Level INTEGER, School TEXT, Details TEXT);
            INSERT INTO spells VALUES (1, 'Funkenspur', 1, 'Hervorrufung', 'Eine Spur aus <em>Licht</em>.');
            CREATE TABLE character_spells (character_id INTEGER, magic_id INTEGER);
            INSERT INTO character_spells VALUES (1, 1);
            CREATE TABLE mp_overrides (
                character_id INTEGER PRIMARY KEY, level_1 INTEGER, level_2 INTEGER, level_3 INTEGER,
                level_4 INTEGER, level_5 INTEGER, level_6 INTEGER, level_7 INTEGER, level_8 INTEGER, level_9 INTEGER
            );
            INSERT INTO mp_overrides VALUES (1, 3, 1, 0, 0, 0, 0, 0, 0, 0);
            CREATE TABLE maps (map_id INTEGER, map_name TEXT);
            INSERT INTO maps VALUES ('', 'Alter Turm');
            CREATE TABLE enemies (enemy_id INTEGER, name TEXT, hp TEXT, ac INTEGER,
                                  att_dexterity INTEGER, speed INTEGER, xp INTEGER, portrait_id TEXT,
                                  att_constitution INTEGER, att_wisdom INTEGER);
            INSERT INTO enemies VALUES (1, 'Moorläufer', '2d6+2', 13, 0, 30, 50, 'moorlaeufer.jpg', 14, 8);
            CREATE TABLE enemy_attacks (enemy_id INTEGER, attack_id INTEGER, attack_name TEXT, attack_description TEXT);
            INSERT INTO enemy_attacks VALUES (1, 1, 'Hieb', 'Treffer im Nahkampf.');
            CREATE TABLE map_enemies (map_id INTEGER, creature_id INTEGER, ind_name TEXT, hp INTEGER);
            INSERT INTO map_enemies VALUES (2, 3, 'Verwaist', 7), ('', 1, 'Wachtposten', 8);
            CREATE TABLE retained_values (id INTEGER PRIMARY KEY, value);
            INSERT INTO retained_values VALUES (1, NULL), (2, X'00FF'), (3, 0.5), (4, char(0)), (5, '');
            CREATE TABLE journalTopics (ID INTEGER PRIMARY KEY, Name TEXT, CreationDate TEXT, ChangeDate TEXT);
            INSERT INTO journalTopics VALUES (1, 'Importiertes Thema', '2025-01-02T18:00:00Z', '2025-01-02T19:00:00Z');
            CREATE TABLE journalItems (ID INTEGER PRIMARY KEY, Text TEXT, CreationDate TEXT, CharaID INTEGER, journalTopicID INTEGER);
            INSERT INTO journalItems VALUES (1, 'Erster Eintrag aus der Testquelle', '2025-01-02T19:00:00Z', 1, 1);
        """)
