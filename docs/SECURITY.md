# Sicherheit

## Befunde im Legacy-System

Die Prüfung stützt sich auf die lokalen Quellen und die Datenbankstruktur. Die folgenden Punkte sind statische Befunde. Erreichbarkeit, Browser-Schutz und Abhängigkeiten wurden nicht dynamisch geprüft.

| Priorität | Befund | Auswirkung |
| --- | --- | --- |
| P0 | [app.py](../app.py) enthält Klartext-Zugangsdaten, statische Benutzer-/Charakterzuordnung und einen fest hinterlegten Flask-Signaturschlüssel. | Kenntnis des Schlüssels untergräbt das Vertrauen in signierte Sessions. Konten und Sitzungssignatur vor einer eventuellen weiteren Freigabe des Legacy-Webservers erneuern. Wiederverwendete Passwörter andernorts ebenfalls rotieren. |
| P0 | Der Flask-Entwicklungsserver bindet auf allen Interfaces, die Steuerung zeigt eine HTTP-URL. `app2.py` hat einen getrennten Debug-Start. | Netzfreigabe würde Anmelde- und Spielerdaten gefährden. Legacy-Webbetrieb auf einen geschützten lokalen Kontext begrenzen. |
| P0 | Routen nutzen uneinheitliche Sessionprüfungen. Direkter Zugriff auf Sessionkeys kann bei fehlender Anmeldung fehlschlagen. `/search_items` setzt keine Anmeldung voraus. Logout lässt Restwerte stehen. | Fehlende zentrale Grenze zwischen angemeldeten Benutzern, Kampagnen und Ressourcen. |
| P1 | Journal schützt sein Formular per Sitzungstoken. Auf anderen Schreibpfaden fehlt konsistenter CSRF-Schutz. Logout ist ein GET. | Schutz aller Zustandsänderungen samt Logout im neuen System einheitlich testen. Die genaue Cross-Origin-Erreichbarkeit hängt zusätzlich von Content-Type und Cookieverhalten ab. |
| P1 | `inventory.html` und `additem.html` setzen datenbasiertes HTML über `innerHTML` ein. `magic.html` markiert formatierte Zauberbeschreibungen mit `safe`, obwohl `bold_dice` den Eingangstext nicht HTML-escapt. | Potenzielle gespeicherte XSS bei kontrollierbaren Namen oder Zaubertexten. Werte als Text rendern. Formatierter Inhalt braucht eine geprüfte Sanitization. |
| P1 | Equip/Unequip und Einkauf verwenden direkte Dictionary-/Listenoperationen und weitgehend ungeprüfte IDs/Mengen. Equip kann die Ausrüstungsliste ändern, ohne dass die Inventarentnahme erfolgreich war. | Inkonsistenz, unerwartete Fehler und unkontrollierte Datenänderungen. |
| P1 | `assets.db` und Python-Bytecode sind versioniert. Die Web-Queue versucht in eine fehlende Log-Tabelle zu schreiben. | Repository und Backups können private Daten enthalten. Ein fehlgeschlagenes Legacy-Logging liefert kein verlässliches Audit. |
| P2 | Eingefrorene Python-Abhängigkeiten und lokale Abweichung bei `pygame`. | Vor dem Release Abhängigkeiten reproduzierbar sperren und separat auf bekannte Sicherheitsprobleme prüfen. |

Die geprüften SQL-Pfade übergeben Werte überwiegend als Parameter. Dynamische Spaltennamen stammen aus Code-Mappings. Eine vollständige Sicherheitsprüfung des laufenden Systems und ein Abhängigkeitsaudit stehen aus.

## Anforderungen an Release 0.1

- Anmeldedaten über einen etablierten Argon2id-Password-Hasher absichern. Einladungen sind zufällig, kampagnengebunden, kurzlebig, einmalig und widerrufbar. Die Datenbank speichert Prüfdigests für Einladungstoken. Einladungsannahme und Verbrauch bilden eine Transaktion.
- Serverseitig widerrufbare, zeitlich begrenzte Sessions verwenden. Session-ID nach Login und Privilegwechsel wechseln. Cookies im HTTPS-Betrieb mit `Secure`, `HttpOnly` und einer bewusst gewählten `SameSite`-Policy setzen. Login und Einladungsannahme begrenzen. Logout per geschütztem POST und serverseitiger Invalidierung umsetzen. [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- Cookie-authentifizierte Schreibanfragen serverseitig gegen CSRF schützen. Originaldaten als Text ausgeben, strikt validierte DTOs verwenden, Requestgröße begrenzen und technische Fehler ohne interne Details zurückgeben. Eine CSP passend zur gebauten App konfigurieren. [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- ADMIN verwaltet Betrieb und Konten. DM verwaltet zugewiesene Kampagnen. PLAYER ändert freigegebene Ressourcen im erlaubten Umfang. SPECTATOR liest bewusst freigegebene Ansichten. Ein globaler ADMIN erhält standardmäßig keine kampagnenfachliche Berechtigung. Mitgliedschaft, Rolle und Objektzugriff serverseitig für jede Aktion prüfen.
- Secrets über Laufzeitkonfiguration bereitstellen, aus Fehlern und Logs fernhalten und für TEST/PROD getrennt vergeben. Caddy terminiert TLS. Backend und PostgreSQL bleiben intern. Proxy-Header nur von der bekannten Proxy-Kette akzeptieren.
- Audit mit Benutzer-ID, Kampagne, Aktion, Ressourcen-ID und Zeit erfassen. Für HP-Änderungen den fachlich nötigen Vorher-/Nachher-Wert protokollieren. Backups geschützt ablegen, Restore testen und Zugriff auf private DB, Notizen und Medien begrenzen.

Release 0.1 verwendet Argon2id und serverseitig widerrufbare Sitzungen mit 12 Stunden Laufzeit. Einladungen verfallen nach 48 Stunden und enthalten im Link ein Fragment. Browser übermitteln den Token bei der Annahme im JSON-Body. Die Datenbank speichert den Digest. Schreibzugriffe erfordern die konfigurierte Origin und bei aktiver Sitzung einen CSRF-Header. Der lokale TEST-Prozess lauscht auf `127.0.0.1`. Für HTTPS ist die Cookie-Policy im Code vorgesehen. Der VPS-Betrieb mit TLS folgt nach der lokalen Abnahme.

## Abnahme für Karte und Medien

Socket.IO-Handshakes benötigen eine gültige Session und Origin-Prüfung. Bei Raumbeitritt und jeder Aktion werden Kampagne, Rolle und Objektzugriff überprüft. Bei Sessionwiderruf oder Änderung von Freigaben werden betroffene Abonnements aktualisiert. Nutzerevents begrenzen und ihre Daten validieren. Snapshots und Deltas verwenden jeweils serverseitige Spielerprojektionen. [OWASP WebSocket Security](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)

Medien per freigegebener ID aus einem privaten Speicher auflösen. Uploads nach Größe, Bildformat und Pixelzahl begrenzen, ein geprüftes Bildformat daraus erzeugen und Dateipfade unter Kontrolle des Servers halten. Verdeckte Inhalte einschließlich Bildkacheln dürfen ohne Sichtfreigabe über API, Assets, Cache, Reconnect oder Socket-Räume nicht abrufbar sein. Negative Integrationstests prüfen Kampagnen-, Rollen- und Asset-Grenzen mit mindestens zwei separaten Spielern.

Der manuelle Nebel für 0.6 speichert eine Sichtmaske pro Karte. Bei aktivem Nebel liefert der Bildendpunkt der Spielleitung das Original und den Mitspielenden ein aus sichtbaren Originalpixeln und einer Deckfarbe zusammengesetztes Raster. Karten- und Porträtantworten tragen `Cache-Control: no-store`. Die Sichtprüfung greift auch bei Aufrufen älterer Bild-URLs und beim Abrufen eines Portraits über seine ID. Die Spielerprojektion zeigt Tokens auf offenen Flächen und eigene freigegebene Figuren. Der Server prüft Bewegungsziele nach dem Einrasten und verweigert Angriffe auf verdeckte Monster. Schäden durch verdeckte Angreifer erscheinen für Spieler mit einer neutralen Beschreibung im Charakterverlauf. Socket.IO sendet eine Änderungsmeldung ohne Karten- oder Tokendaten und der Browser lädt anschließend die autorisierte Projektion.

Bei automatischer Sicht darf ein Spieler eine freigegebene Figur in ein benachbartes verdecktes Rasterfeld bewegen. Der Server berechnet das aufgedeckte Gebiet anhand des eingerasteten Ziels und des Sichtradius der Karte. Position und Sichtmaske werden in derselben Transaktion gespeichert.

Regeltexte und Medien erhalten im späteren Import eine Quellen- und Lizenzreferenz. Freigabe auf einem VPS erfolgt erst nach Klärung, welche Bestände für die beabsichtigte private Nutzung und Verteilung geeignet sind.
