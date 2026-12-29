# DND-Assistant – Projektüberblick und Kurzanleitung

Die Web-App unterstützt Kampagnen, Charaktere, Begegnungen, Journal und interaktive Battle Maps mit Tokenporträts. Die ersten Funktionen für Release 0.5 sind Regelversionen und Stufenaufstiege. **Legacy TEST** enthält die bereits übernommenen Inhalte aus der Desktop-Anwendung.

## Web-App öffnen

Öffne die lokale Web-App und melde dich mit deinem VTT-Konto an. Neue Spieler- und Gastkonten werden über einen Einladungslink angelegt. Für einen Test mit mehreren Rollen auf demselben Rechner öffnest du die App in getrennten Browserprofilen. [Lokale Web-App](http://127.0.0.1:8080)

Falls die vorbereitete TEST-Umgebung nach einem Rechnerneustart noch nicht läuft, führe die Befehle in PowerShell im Projektordner aus. Bei bereits laufendem PostgreSQL genügt der zweite Befehl.

```powershell
.\.vtt-local\pgsql\bin\pg_ctl.exe start -D .\.vtt-local\pgdata -l .\.vtt-local\postgres.log -w
.\.venv-vtt\Scripts\python.exe -B .\.vtt-local\run.py vtt
```

## Eine neue Kampagne starten

1. Melde dich mit dem **Betriebskonto (ADMIN)** an. Öffne **Deine Kampagnen → Neue Kampagne**, gib den Kampagnennamen ein, wähle die Regelversion und klicke **Kampagne anlegen**. Die App öffnet das **DM-Dashboard** und trägt dein Konto als Spielleitung (DM) ein.
2. Öffne **Gruppe → Charakter oder NSC anlegen**. Wähle **Spielercharakter** oder **NSC** und erfasse Name, Klasse, Spezies, Stufe, maximale Trefferpunkte (TP), Rüstungsklasse und Attribute. Bei Spielern in SRD-Kampagnen steht die Subklasse ab ihrer Freischaltstufe zur Auswahl.
3. Lege unter **Monster** die Gegner für die Runde an. Unter **Stammdaten → Gegenstände** kannst du Startausrüstung erfassen, die deine Gruppe anschließend aus dem Kampagnenkatalog anfragt.
4. Öffne **Kampagne verwalten → Einladungen**. Wähle **Mitspielend** für Spielerinnen und Spieler oder **Gast** für Lesezugriff. Klicke **Einladung erstellen** und kopiere den vollständigen Link. Jede Einladung gilt 48 Stunden und kann einmal verwendet werden. Offene Links lassen sich widerrufen.
5. Die eingeladene Person öffnet den Link und legt mit Anzeigename, Benutzername und eigenem Passwort ein Konto an. Hat sie bereits ein VTT-Konto, wählt sie **Mit vorhandenem Konto anmelden** und anschließend **Einladung annehmen**. Der Link der lokalen TEST-Instanz ist auf demselben Rechner erreichbar.
6. Klicke als DM in **Kampagne verwalten** auf **Aktualisieren**. Setze unter **Charakterfreigaben** das Häkchen beim passenden Mitglied und Charakter. Der Bogen erscheint danach in dessen Kampagne. Zum Entziehen entfernst du das Häkchen wieder. Gäste können freigegebene Bögen, Karten und Journalthemen lesen.
7. Lege für die erste Szene eine **Begegnung** an, lade bei Bedarf eine **Battle Map** hoch und gib sie frei. Die Gruppe findet die Karte auf der Kampagnenseite und aus dem Charakterbogen heraus.

Die Browseranlage startet mit einer leeren Kampagne. Für eine Runde mit übernommenen Charakteren, Katalogen und Karten verwende den Importablauf mit dem Regelpaket Legacy. [Kampagne mit Legacy-Daten](#kampagne-mit-legacy-daten)

## Funktionen im Spiel

### Charakterbogen

Öffne in der Kampagne den Namen des Charakters. Die Abschnitte stehen auch am Smartphone zur Verfügung.

| Bereich | Bedienung |
| --- | --- |
| **Übersicht** | Lies Attribute, Modifikatoren, Fertigkeiten, Rettungswürfe, Basis-Rüstungsklasse und Initiative ab. Mit **Trefferpunkte ändern** kannst du den aktuellen TP-Wert korrigieren. |
| **Inventar** | Öffne **Stapel ändern**, wähle Menge und eine verfügbare Aktion wie **Ausrüsten**, **Ablegen**, **Verbrauchen** oder **Entfernen**. Suche für neue Gegenstände unter **Gegenstand anfragen** im Katalog. Die Spielleitung entscheidet unter **Kampagne verwalten → Offene Gegenstandsanfragen**. Freigegebene Gegenstände erscheinen im Inventar. |
| **Zauber** | Öffne zugeordnete Zauber für ihre Details oder suche weitere Zauber im **Zauberkatalog**. Die Spielleitung kann gefundene Zauber zuordnen. Bei **Zauberplätze** verbraucht **−** einen Platz des Grads, **+** korrigiert den Verbrauch. Als DM kannst du über **Platzlimits bearbeiten** die Höchstwerte setzen und mit **Klassenwerte verwenden** zurücksetzen. |
| **Aktionen** | Setze temporäre TP, wende Schaden an und füge Zustände hinzu oder entferne sie. Würfle beispielsweise `1d20+3`. Bei **Kurze Rast** kannst du verfügbare Trefferwürfel einsetzen, sofern Klasse und Konstitution hinterlegt sind. Bei mindestens 1 TP kannst du **Lange Rast ausführen**. Sie füllt TP und Zauberplätze, setzt temporäre TP zurück und gibt Trefferwürfel nach dem Regelstand der Kampagne zurück. |
| **Verlauf** | Sieh nach, wer wann TP, Ausrüstung, Zauberplätze und Zustände geändert sowie gewürfelt oder gerastet hat. Bei einer Konfliktmeldung aus einem anderen Tab prüfe vor dem Speichern den aktuellen Stand. |
| **Stufenaufstieg** | Wähle den TP-Wert und gegebenenfalls die Subklasse. In 2024-Kampagnen sehen Mitspielende in der Vorschau auch neue Fähigkeiten und können passende Attributsverbesserungen auswählen. Die Spielleitung kann den Aufstieg speichern und als letzte Charakteränderung zurücknehmen. [Regelversionen](RULES.md#stufenaufstieg-verwenden) |
| **Fähigkeiten** | Im Charakterbogen einer 2024-Kampagne findest du die auf deiner Stufe freigeschalteten Klassen- und Subklassenfähigkeiten mit Kurzbeschreibungen. |
| **Werte bearbeiten** | Als Spielleitung kannst du Klasse, Subklasse, Spezies, Klassenfertigkeiten und die Statuswerte des Bogens gemeinsam speichern. Leere Bonusfelder verwenden den Attributsmodifikator und gegebenenfalls den Übungsbonus. Ein eingetragener Wert setzt den Gesamtbonus. Wenn du das TP-Maximum unter die aktuellen TP senkst, werden unveränderte aktuelle TP auf das neue Maximum begrenzt. Die Änderung erscheint im Verlauf. |

Die Auswahl enthält die Klassen und Spezies des jeweiligen Grundregelwerks, den Artificer und weitere Spezies aus offiziellen Zusatzbüchern. Unter **Eigene Spezies** kannst du Kampagnenoptionen ergänzen. Fertigkeitsübungen wählst du aus der Liste der Klasse. Übung in Rettungswürfen folgt der Klasse. [Klassen und Übung](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes) · [Spezies 2024](https://www.dndbeyond.com/posts/1783-the-10-species-in-the-2024-players-handbook) · [Völker 2014](https://www.dndbeyond.com/sources/dnd/basic-rules-2014/races) · [Artificer](https://www.dndbeyond.com/sources/dnd/efota)

### Spielleitung und Begegnungen

- **Charaktere → Charakter anlegen** auf der Kampagnenseite öffnet das Formular für einen Spielercharakter oder NSC. Gib die Startwerte ein und speichere. Der neue Bogen öffnet sich direkt. Unter **Kampagne verwalten → Charakterfreigaben** gibst du ihn dem passenden Mitglied frei.
- **Charakterbogen → Werte bearbeiten → Figur verwalten** bietet **Deaktivieren** und **Charakter löschen**. Deaktivierte Figuren verschwinden für Spieler aus der Kampagne und von der Battle Map. Ihre Einträge und Freigaben bleiben erhalten. Öffne sie unter **DM-Dashboard → Gruppe**, um sie zu reaktivieren. Dauerhaft löschen kannst du Figuren ohne Import-, Begegnungs-, Karten- oder Journalbezug nach einer zweiten Bestätigung.
- **DM-Dashboard → Gruppe** öffnet die Charaktere und NSCs. Unter **Kampagne** kannst du den Namen und nach einer Vorschau die Regelversion ändern. Das Betriebskonto kann Zauber und Gegenstände aus dieser Kampagne für alle Kampagnen freigeben. **Kampagne verwalten** führt zu Einladungen, Freigaben und Gegenstandsanfragen. [Regeln und Katalogfreigabe](RULES.md)
- **DM-Dashboard → Monster** pflegt Monsterwerte, Notizen und Aktionen. **Stammdaten → Gegenstände** bzw. **Zauber** öffnet den jeweiligen Kampagnenkatalog. Suche nach Namen, wähle einen Treffer zur Bearbeitung oder lege einen neuen Eintrag an. In langen Trefferlisten kannst du im Ergebnisbereich scrollen.
- **DM-Dashboard → Begegnungen → Neue Begegnung** legt einen Entwurf an. Füge Charaktere, NSCs und eine oder mehrere Instanzen eines Monsters hinzu. Entferne bei Bedarf Beteiligte aus dem Entwurf. Du kannst die Initiative setzen oder **Fehlende Initiative würfeln** nutzen. **Begegnung starten** würfelt noch fehlende Werte und beginnt Runde eins.
- **Nächster Zug** wechselt zum nächsten Beteiligten und nach dem letzten zur nächsten Runde. Du kannst im Kampf die TP jeder Monsterinstanz separat speichern und ihre **Monsteraktionen** öffnen. Charakter-TP bearbeitest du über den verlinkten Bogen. Schließe den Kampf über **Begegnung beenden** und **Ende bestätigen** ab.

### Battle Maps

1. Wähle als DM **Battle Maps → Karte anlegen** und lade ein PNG-, JPEG- oder WebP-Bild bis 12 MB hoch. Wähle bei Bedarf **Beteiligte aus Begegnung**, um deren Figuren als Startaufstellung zu übernehmen.
2. Platziere weitere Figuren über **Token hinzufügen**. Ziehe einen Token oder setze seine Koordinaten unter **Tokens**. Dort kannst du ihn auch wieder entfernen. Nutze die Zoomtasten oder das Mausrad für den Maßstab, ziehe eine freie Fläche zum Verschieben und klicke **Ganze Karte anzeigen** zum Einpassen. Unter **Karteneinstellungen** legst du Rastergröße, Ursprung, Anzeige und Ausrichtung am Raster fest.
3. Wähle unter **Tokens** eine Figur aus. Lade bei **Tokenbild** ein Porträt hoch oder ersetze es. Das Bild gilt für dieselbe Figur auf allen Karten der Kampagne. Steht kein Bild zur Verfügung, erscheinen Initialen.
4. Klicke **Karte freigeben**. Die Karte erscheint bei den Kampagnenmitgliedern. Mitspielende können Tokens der ihnen freigegebenen Charaktere bewegen. **Live verbunden** zeigt die aktive Synchronisierung an. Gespeicherte Tokenpositionen erscheinen beim erneuten Öffnen. Mit **Freigabe aufheben** stellst du die Karte wieder auf privat.

### Fog of War

1. Öffne als Spielleitung eine Battle Map. Wähle im Panel **Fog of War** rechts oberhalb von **Tokens** die **Sicht beim Bewegen** und klicke **Nebel aktivieren**. Beim ersten Aktivieren ist die ganze Karte verhüllt. Getönte Flächen markieren die verhüllten Bereiche in deiner Ansicht. Die Spieleransicht zeigt den Nebelstatus neben der Verbindungsanzeige. Du kannst den Nebel bereits im privaten Entwurf vorbereiten und die Karte anschließend freigeben.
2. Wähle **Aufdecken** oder **Verhüllen**. Klicke ein Rasterfeld an oder ziehe einen Bereich auf, um mehrere Felder zu bearbeiten. Mit **Tokens bewegen** wechselst du zurück zur Kartensteuerung. Beim Bearbeiten kannst du die Karte mit gedrückter Alt-Taste oder der mittleren Maustaste verschieben.
3. Die freigegebenen Flächen gelten für die ganze Gruppe. Bei einer Bewegung öffnet sich standardmäßig ein Radius von zwei Rasterfeldern um das Ziel einer Spielerfigur. Spieler können in ein benachbartes verdecktes Feld ziehen oder sich auf bereits aufgedeckte Felder bewegen. Eigene freigegebene Tokens bleiben auch im Nebel sichtbar. Sichtbare Monster stehen als Angriffsziele zur Wahl.
4. Unter **Sicht beim Bewegen** wählst du den Radius pro Karte. **Manuell** lässt die Spielleitung die sichtbaren Bereiche mit **Aufdecken** und **Verhüllen** bestimmen. Verschiebt die Spielleitung eine Figur mit Spielerfreigabe, greift der eingestellte Radius ebenfalls.
5. **Alles verhüllen** setzt die Karte vollständig in den Nebel. **Nebel deaktivieren** zeigt die ganze Karte und speichert die bisherigen Freigaben für eine spätere Reaktivierung. Änderungen werden live übertragen und bleiben beim erneuten Öffnen erhalten.

### Auf der Karte angreifen

1. Platziere die Figuren und klicke rechts unter **Initiative** auf **Kampf vorbereiten**. Das legt eine Begegnung mit den Tokens der Karte an. Bei einer vorhandenen Begegnung im Entwurf kannst du neu platzierte Tokens vorab über **Tokens übernehmen** ergänzen.
2. In einer freigegebenen Karte können Mitspielende für ihre Figuren **Initiative würfeln** oder ein selbst gewürfeltes **W20-Ergebnis** eintragen. Der Server addiert den Initiativebonus. Wo der Bonus fehlt, verwendet die App den Geschicklichkeitsmodifikator oder `0` bei fehlendem Attribut.
3. **Kampf starten** würfelt alle offenen Initiativen. Erfasste Ergebnisse gelten weiter. Die Reihenfolge läuft absteigend nach Wert. Bei Gleichstand entscheidet die Reihenfolge der Aufnahme in die Begegnung. **Nächster Zug** aktualisiert die Liste und markiert den aktiven Token. Spieler sehen eigene Figuren und sichtbare Gegner in der Reihenfolge.
4. **Kampf beenden → Ende bestätigen** schließt die Begegnung. **Kampf vorbereiten** legt auf derselben Karte eine neue Begegnung an.

#### Angriffe ausführen

1. Wähle deinen Token auf der Karte oder in der Liste **Tokens**. Ziehe ihn bei Bedarf in Reichweite.
2. Klicke **Angriff starten**. Wähle den markierten Gegner auf der Karte oder im Feld **Angriffsziel**. Mitspielende verwenden ihre freigegebenen Charaktere gegen Monster. Die Spielleitung kann mit jedem Token andere Figuren auf der Karte angreifen.
3. Wähle im Fenster eine ausgerüstete Waffe, einen zugeordneten Zauber oder eine hinterlegte Fähigkeit. Bei langen Listen hilft **Angriffe anzeigen**. Angriffe außerhalb ihrer Reichweite sind ausgegraut. Waagerechte, senkrechte und diagonale Schritte zählen je ein Rasterfeld.
4. Trage bei Bedarf **Zusatzschaden (optional)** ein und klicke **Angriff würfeln**. Der feste Zusatzschaden zählt bei einem Treffer einmal. Die Karte aktualisiert die TP live und verbraucht bei Charakteren zuerst temporäre TP. Monster aus einer Begegnung verwenden die TP ihrer Instanz im Tracker. Frei platzierte Monster haben eigene TP pro Token.
5. Ausgerüstete Legacy-Waffen mit Würfelwerten erhalten einen Vorschlag aus dem passenden Attributsmodifikator und dem Übungsbonus. Ein verknüpftes DM-Profil ersetzt diesen Vorschlag. [Waffenregeln](https://www.dndbeyond.com/sources/dnd/br-2024/equipment/)
6. Wähle als Spielleitung bei einem beliebigen Token **Freier Angriff**. Du kannst einen Angriffsbonus und Schadenswürfel eingeben oder den ermittelten Schaden direkt anwenden. Unter **Angriffe für … → Angriff hinzufügen** speicherst du wiederkehrende Angriffe für die Figur. Monster-TP lassen sich im Token-Panel korrigieren.

#### Zauber auf ein Ziel wirken

1. Wähle einen im Bogen zugeordneten Schadenszauber. Für Zauber ab Grad 1 wählst du einen verfügbaren normalen Zauberplatz ab diesem Grad. Der Platz wird beim Wirken im Charakterbogen gebucht, auch bei einem Fehlschlag. Zaubertricks benötigen keinen Platz. [Zauberregeln 2024](https://www.dndbeyond.com/sources/dnd/br-2024/spells)
2. Der Dialog zeigt, ob der Zauber gegen die Rüstungsklasse würfelt oder das Ziel einen Rettungswurf ablegt. Im 2024-Paket würfelt etwa **Poison Spray** gegen die Rüstungsklasse. Bei **Inflict Wounds** halbiert ein gelungener Konstitutionsrettungswurf den Schaden. Zaubertricks und höhere Plätze erhöhen den Schaden gemäß der jeweiligen Kampfregel. [Hinterlegte Zauber und Regeln](RULES.md#kampfregeln-für-zauber-und-fähigkeiten)
3. Für Figuren verwendet der Server die Rettungswurfboni aus dem Charakterbogen. Für Monster gelten die unter **DM-Dashboard → Monster → Rettungswurfboni** gespeicherten Werte, mit dem Attributsmodifikator als Standard. Im Angriffsfenster kann die Spielleitung einen abweichenden Bonus für den aktuellen Wurf eintragen oder bei einer Freiwirkung **Ohne Zauberplatz** wählen.
4. Bei anderen Schadenszaubern kannst du die Werte aus der Runde mit **Manuelle Auswertung** eintragen. Auslöser, Zusatzeffekte, Flächenzauber, Konzentration und Paktplätze handhabt ihr am Spieltisch.

#### Eigene Zauber und Fähigkeiten automatisieren

1. Öffne als Spielleitung **DM-Dashboard → Stammdaten → Zauber**. Wähle einen Eintrag und entscheide unter **Kampfregel**, ob er das Regelpaket, die manuelle Auswertung, einen Trefferwurf oder einen Rettungswurf verwendet. Bei einer eigenen Kampfregel trägst du Schaden und Reichweite in Rasterfeldern ein. Für einen Rettungswurf wählst du das Attribut und optional halben Schaden bei Erfolg. Die App berechnet den Zauber-SG aus dem Charakterbogen.
2. Bei eigenen Zaubertricks kannst du einen zusätzlichen Schadenswürfel ab Charakterstufe 5, 11 und 17 einstellen. Bei Zaubern ab Grad 1 lässt sich die Zahl der zusätzlichen Würfel je höherem Platzgrad speichern. **Regelpaket verwenden** setzt eine eigene Kampfregel zurück.
3. Wähle auf der Karte einen Token und öffne **Angriffe für … → Angriff hinzufügen**. Für eine Fähigkeit wählst du **Fähigkeit** als Angriffsart. Hinterlege einen Angriffsbonus oder wähle **Rettungswurf** und setze das Attribut und den SG. Speichere Schaden, Reichweite und bei Bedarf **Halber Schaden bei Erfolg**. Danach ist die Fähigkeit bei der Zielwahl verfügbar.

### Journal und Sitzungsnotizen

Öffne **Journal → Neues Thema** als Spielleitung. Wähle **Journal** oder **Sitzungsnotizen** und die Sichtbarkeit **Nur Spielleitung** oder **Kampagne**. Öffne das Thema und nutze **Eintrag hinzufügen**. Über **Mit Kampagne teilen** gibst du ein privates Thema frei. Mitspielende können in geteilten Journalthemen schreiben und freigegebene Sitzungsnotizen lesen.

## Bisherige Umsetzung und Infrastruktur

| Stand | Umgesetzt |
| --- | --- |
| **0.1** | Browser-Anmeldung, Kampagnenrollen, Einladungen, Charakterfreigaben, SQLite-Import und Charakterbögen mit gespeicherten TP-Änderungen. |
| **0.2** | Inventar- und Ausrüstungsaktionen, Gegenstandsfreigaben, Zauberplätze, Würfel, Rasten, Zustände, Historie, Journal und Sitzungsnotizen. |
| **0.3** | DM-Dashboard, Schnellanlage von Charakteren und NSCs, Kampagnen- und Katalogpflege, Begegnungen mit separaten Monsterinstanzen und Initiative. |
| **0.4** | Interaktive Karten mit Raster, Zoom, gespeicherten Tokenpositionen, Freigabe und Echtzeitsynchronisierung. Tokenporträts aus Legacy-Bildern und Uploads. |
| **0.5, erster Schritt** | Feste Regelversion pro Kampagne und Einzelklassen-Stufenaufstieg mit Vorschau, Subklassenwahl und Rücknahme. |
| **0.5, Stufenaufstieg 2024** | Klassen- und Subklassenfähigkeiten in Vorschau und Charakterbogen, Vorschau für Mitspielende und regelgeprüfte Attributsverbesserungen. |
| **0.5, Kartenkampf** | Zielwahl, hinterlegte Waffen-, Zauber- und Fähigkeitsangriffe, Treffer- und Schadenswürfe sowie synchronisierte Trefferpunkte. |
| **0.6, erster Schritt** | Manueller Fog of War mit gemeinsamem Sichtstand pro Karte, serverseitig maskiertem Kartenbild und gefilterten Tokens. |
| **0.6, Erkunden** | Bewegungen von Spielerfiguren decken Felder im einstellbaren Sichtradius auf. |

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
