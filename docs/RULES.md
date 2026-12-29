# Regelversionen und Stufenaufstieg

## Stand von Release 0.5

Beim Anlegen einer Kampagne wählt das Betriebskonto **Legacy**, **D&D 5e (2014)** oder **D&D 5e (2024)**. Die Kampagne referenziert die konkrete Version in `ruleset_versions`. Ein SQLite-Import startet mit `legacy`. Neue Regelstände erhalten einen eigenen Code. Die Kampagne zeigt ihren aktiven Regelstand auf der Startseite und im DM-Dashboard.

| Code | Regelstand |
| --- | --- |
| `legacy` | Bisherige lokale Regeln und importierte Klassenbezeichnungen. |
| `srd-5.1` | Grundregeln für Einzelklassen aus SRD 5.1 zur Ausgabe von 2014. |
| `srd-5.2.1` | Grundregeln für Einzelklassen aus SRD 5.2.1 zur Ausgabe von 2024. |

In SRD-Kampagnen wählt die Spielleitung bei der Schnellanlage eine Klasse aus dem Paket. Ab der Freischaltstufe stehen die hinterlegten Subklassen zur Wahl. Das 2024-Paket enthält Kurzbeschreibungen zu den Fähigkeiten der zwölf SRD-Klassen und ihrer SRD-Subklassen. Battle Master, Circle of the Moon und Bladesinger sind als weitere Subklassen enthalten. [Quellen](#quellen)

## Regelversion einer bestehenden Kampagne wechseln

1. Öffne als Spielleitung **DM-Dashboard → Kampagne → Regelversion** und wähle das gewünschte Paket.
2. Klicke **Wechsel prüfen**. Die Vorschau zeigt geänderte Zauberplatzlimits und Hinweise zu vorhandenen Klassen und Subklassen.
3. Klicke **Regelversion übernehmen**. Berechnungen für Rasten, Zauberplätze und Stufenaufstiege verwenden ab dann das gewählte Paket. Der Wechsel wird protokolliert. Bei einer zwischenzeitlichen Charakteränderung berechne die Vorschau erneut.

Der Wechsel übernimmt die gespeicherten Werte, den Ressourcenverbrauch und manuelle Zauberplatzlimits. Bei einer bereits gewählten Subklasse gilt die Freischaltstufe des Zielpakets. Eine importierte Figur mit der Klasse `Wizard (Bladesinger)` zeigt im 2024-Paket die Magierfähigkeiten und ab Stufe 3 die Bladesinger-Fähigkeiten. Eine ausdrücklich gewählte Subklasse hat Vorrang.

## Zauber und Gegenstände gemeinsam nutzen

Aktiviere mit dem Betriebskonto in der Quellkampagne **DM-Dashboard → Kampagne → Gemeinsamer Katalog → Zauber und Gegenstände für alle Kampagnen freigeben**. Speichere die Katalogfreigabe. Die Quellkampagne liefert ihre Zauber und Gegenstände an die Kataloge aller Kampagnen. Die Spielleitung pflegt die Vorlagen in der Quellkampagne.

Der gemeinsame Katalog erscheint in den Stammdaten. Mitspielende können aus dem Inventar Gegenstände anfragen und im Tab **Zauber** den Katalog durchsuchen. Die Spielleitung kann dort Zauber manuell zuordnen. Bei der ersten Verwendung eines gemeinsamen Eintrags erstellt die App eine lokale Kopie mit Herkunft und verwendet sie für spätere Anfragen und Zuordnungen erneut. Der Katalog bevorzugt eine vorhandene lokale Kopie. Die Regelversion einer Kampagne steuert ihre Berechnungen, die freigegebenen Katalogdaten kommen aus der Quellkampagne.

## Kampfregeln für Zauber und Fähigkeiten

Das 2024-Paket enthält strukturierte Regeln für die Schadensauswertung einzelner Ziele. Die App ordnet sie über den englischen Zaubernamen und den Grad zu und verwendet fünf Fuß pro Rasterfeld. Die Beschreibung im Katalog dient als Nachschlagetext. Unter **Kampfregel** steht die Auswertung, die der Kartenkampf verwendet. [SRD 5.2.1, Zauberbeschreibungen](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=108)

| Auswertung | Zauber im 2024-Paket |
| --- | --- |
| Trefferwurf gegen Rüstungsklasse | Chill Touch, Fire Bolt, Guiding Bolt, Poison Spray, Ray of Frost, Ray of Sickness, Shocking Grasp |
| Rettungswurf mit halbem Schaden bei Erfolg | Hellish Rebuke (Geschicklichkeit), Inflict Wounds (Konstitution) |
| Rettungswurf mit 0 Schaden bei Erfolg | Sacred Flame (Geschicklichkeit), Vicious Mockery (Weisheit) |

Die Zauberwerte verwenden bei unterstützten Klassen das Klassenattribut und den Übungsbonus. Ein höherer normaler Zauberplatz erhöht den Schaden bei Guiding Bolt, Hellish Rebuke, Inflict Wounds und Ray of Sickness. Der Schaden der hinterlegten Zaubertricks steigt bei Stufe 5, 11 und 17. Legacy und SRD 5.1 verwenden weiter ihre bestehenden vier Kampfregeln für Fire Bolt, Guiding Bolt, Hellish Rebuke und Sacred Flame.

Die Spielleitung pflegt eigene Kampfregeln pro Zaubereintrag. Bei der ersten Zuordnung eines gemeinsamen Zaubers übernimmt die lokale Kopie seine aktuelle Kampfregel. Die Spielleitung kann bereits vorhandene lokale Kopien einzeln bearbeiten. Waffen- und Fähigkeitsprofile werden pro Charakter oder Monster gespeichert. Bei einem Fähigkeitsprofil mit Rettungswurf hinterlegt die Spielleitung einen festen SG. Für Monster übernimmt die Datenbank gültige Attributswerte aus dem Legacy-Import. Ein kompletter Rettungswurfbonus lässt sich pro Attribut hinterlegen. [Kurzanleitung zum Einrichten](QUICKSTART.md#eigene-zauber-und-fähigkeiten-automatisieren)

Flächenziele, Konzentration, Zaubervoraussetzungen wie Reaktionsauslöser, Heilung, Spezialressourcen sowie Zustände und weitere Zusatzeffekte wertet ihr am Spieltisch aus. Bei ausgewählten Zaubern erinnert der Angriffsdialog an den Zusatzeffekt.

## Stufenaufstieg verwenden

1. Öffne den Charakterbogen und den Tab **Stufenaufstieg**. Die Spielleitung kann Aufstiege speichern. In 2024-Kampagnen können Mitspielende für ihre freigegebenen Figuren eine Vorschau berechnen.
2. Wähle **Fester Klassenwert** oder gib ein Würfelergebnis ein. Wenn eine Subklasse fällig ist, zeigt die Auswahl im 2024-Paket ihre neu verfügbaren Fähigkeiten an.
3. Wähle auf passenden Stufen **+2 auf ein Attribut** oder **+1 auf zwei Attribute** bis maximal 20. Nutzt du ein anderes Talent, wähle es am Spieltisch. Erhöht sich dein Konstitutionsmodifikator, steigt das TP-Maximum auch für alle bisherigen Stufen. [Grundregeln zur Charaktererstellung](https://www.dndbeyond.com/sources/dnd/br-2024/creating-a-character) · [Ability Score Improvement](https://www.dndbeyond.com/feats/1789092-ability-score-improvement)
4. Klicke **Vorschau berechnen**. Du siehst Änderungen an TP-Maximum, Attributen, Übungsbonus, Zauberplätzen und neuen Fähigkeiten. Das 2024-Paket zeigt auch Änderungen an Inspirationswürfel, Hinterhältigem Angriff, Kampfkunstwürfel, Fokuspunkten und Paktplätzen. Manuelle Platzlimits gelten beim Aufstieg weiter.
5. Klicke als Spielleitung **Stufenaufstieg anwenden**. Der Server berechnet das Ergebnis erneut und prüft die Charakterrevision. Der Tab **Fähigkeiten** zeigt im 2024-Paket sämtliche freigeschalteten Klassen- und Subklassenfähigkeiten. Aktuelle TP und bereits verbrauchte Ressourcen werden aus dem bisherigen Bogen übernommen.
6. Solange der Aufstieg die letzte Änderung am Charakter ist, setzt **Stufenaufstieg zurücknehmen** Stufe, TP-Maximum, Subklasse und verbesserte Attribute zurück. Auch der Tab **Fähigkeiten** zeigt dann wieder den früheren Stand. Der Charakterverlauf protokolliert Aufstieg und Rücknahme.

Weitere Talente, Fertigkeitsentscheidungen und neue Zauber wählt ihr am Spieltisch. Fähigkeiten im Bogen geben die Regeln als Kurzbeschreibung wieder. Spezialressourcen wie Fokuspunkte und Paktplätze verwaltet ihr am Spieltisch.

Die normalen Zauberplätze und die Trefferwürfelregeneration richten sich nach dem Regelstand. Paladine und Waldläufer haben im 2024-Paket bereits auf Stufe 1 normale Zauberplätze. Die kurze Rast beginnt dort ab 1 TP und heilt pro eingesetztem Trefferwürfel mindestens 1 TP. Die lange Rast gibt im 2024-Paket alle verbrauchten Trefferwürfel zurück. Legacy und SRD 5.1 geben bis zur abgerundeten Hälfte zurück, mindestens einen, sofern ein Würfel verbraucht war.

## Quellen

Die maschinenlesbaren Grundregeln, Stufentabellen und SRD-Subklassen basieren auf dem *System Reference Document 5.1* und dem *System Reference Document 5.2.1* von Wizards of the Coast LLC, lizenziert unter CC BY 4.0. Die Implementierung verwendet eigene deutsche Bedien-, Berechnungs- und Zusammenfassungstexte. [SRD 5.1](https://media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf) · [SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf) · [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/)

Die Kurzbeschreibungen zu Battle Master, Circle of the Moon und Bladesinger beziehen sich auf die öffentlichen Übersichten von D&D Beyond. [Kämpfer 2024](https://www.dndbeyond.com/posts/1746-2024-fighter-vs-2014-fighter-whats-new) · [Circle of the Moon 2024](https://www.dndbeyond.com/posts/1755-the-2024-circle-of-the-moon-druid-and-changes-to) · [Bladesinger in Heroes of Faerûn](https://www.dndbeyond.com/posts/2082-weave-your-tale-in-the-forgotten-realms-with-8)
