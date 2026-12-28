from dataclasses import dataclass


@dataclass(frozen=True)
class Feature:
    level: int
    title: str
    description: str


SPELLCASTING = "Du erhältst die Zauberregeln und Zauberauswahl deiner Klasse."
WEAPON_MASTERY = "Wähle Waffen, deren Meisterschaftseigenschaften du nutzen kannst."
EXTRA_ATTACK = "Mit der Angriffsaktion kannst du zweimal angreifen."
FIGHTING_STYLE = "Wähle ein Talent für einen Kampfstil."

# SRD 5.2.1 (CC BY 4.0). Titles and explanations are German annotations of the level tables.
CLASS_FEATURES = {
    "barbarian": (
        Feature(1, "Kampfrausch", "Ein Rausch stärkt deine Nahkampfangriffe und gibt dir Widerstand gegen körperlichen Schaden."),
        Feature(1, "Ungerüstete Verteidigung", "Ohne Rüstung darfst du Geschicklichkeit und Konstitution für deine Basis-RK verwenden."),
        Feature(1, "Waffenmeisterschaft", WEAPON_MASTERY),
        Feature(2, "Gefahrengespür", "Du kannst Geschicklichkeitsrettungswürfe mit Vorteil ablegen, solange du handlungsfähig bist."),
        Feature(2, "Rücksichtsloser Angriff", "Du kannst Vorteil für deine stärkebasierten Angriffe wählen. Dadurch wirst du leichter getroffen."),
        Feature(3, "Urtümliches Wissen", "Du übst eine weitere Klassenfertigkeit und kannst im Rausch bestimmte Proben mit Stärke ablegen."),
        Feature(5, "Zusätzlicher Angriff", EXTRA_ATTACK),
        Feature(5, "Schnelle Bewegung", "Deine Bewegungsrate steigt ohne schwere Rüstung."),
        Feature(7, "Wilder Instinkt", "Bei Initiativewürfen hast du Vorteil."),
        Feature(7, "Instinktiver Vorstoß", "Beim Eintritt in den Rausch kannst du dich zusätzlich bewegen."),
        Feature(9, "Brutaler Schlag", "Du kannst auf Vorteil durch den rücksichtslosen Angriff verzichten, um Zusatzschaden und einen Effekt auszulösen."),
        Feature(11, "Unerbittlicher Rausch", "Ein Konstitutionsrettungswurf kann verhindern, dass du im Rausch bei 0 TP zusammenbrichst."),
        Feature(13, "Verbesserter brutaler Schlag", "Du erhältst weitere Effekte für den brutalen Schlag."),
        Feature(15, "Anhaltender Rausch", "Dein Rausch hält ohne regelmäßige Verlängerung an. Bei Initiative kannst du Rausche zurückgewinnen."),
        Feature(17, "Mächtiger brutaler Schlag", "Der Zusatzschaden steigt und du kannst zwei Effekte kombinieren."),
        Feature(18, "Unbezwingbare Kraft", "Dein Stärkewert dient bei bestimmten Stärkewürfen als Mindestresultat."),
        Feature(20, "Urtümlicher Champion", "Stärke und Konstitution steigen um je 4. Ihr dadurch zulässiges Maximum steigt auf 25."),
    ),
    "bard": (
        Feature(1, "Bardische Inspiration", "Gib einer anderen Figur einen Inspirationswürfel für einen misslungenen W20-Wurf."),
        Feature(1, "Zauberwirken", SPELLCASTING),
        Feature(2, "Expertise", "Wähle zwei geübte Fertigkeiten. Für sie gilt dein doppelter Übungsbonus."),
        Feature(2, "Tausendsassa", "Für bestimmte ungeübte Attributsproben gilt dein halber Übungsbonus."),
        Feature(5, "Quelle der Inspiration", "Inspiration kehrt bei kurzer oder langer Rast zurück und lässt sich mit einem Zauberplatz auffüllen."),
        Feature(7, "Gegengesang", "Du kannst auf Verzaubern oder Verängstigen reagieren und einen weiteren Rettungswurf ermöglichen."),
        Feature(9, "Weitere Expertise", "Wähle zwei weitere geübte Fertigkeiten für Expertise."),
        Feature(10, "Magische Geheimnisse", "Du darfst bei bestimmten Zauberwahlen auch aus den Listen von Druide, Kleriker und Magier wählen."),
        Feature(18, "Überlegene Inspiration", "Ein Initiativewurf kann deine Inspiration wieder auf bis zu zwei Einsätze auffüllen."),
        Feature(20, "Worte der Schöpfung", "Du erhältst zwei ständig vorbereitete Machtwort-Zauber und kannst damit ein zusätzliches Ziel wählen."),
    ),
    "cleric": (
        Feature(1, "Zauberwirken", SPELLCASTING),
        Feature(1, "Göttliche Ordnung", "Wähle eine Ausrichtung, die deine Rüstungsausbildung oder deine Magie und Kenntnisse stärkt."),
        Feature(2, "Göttliche Macht kanalisieren", "Nutze göttliche Energie zum Heilen, für Schaden oder um Untote zu vertreiben."),
        Feature(5, "Untote versengen", "Dein Vertreiben von Untoten kann zusätzlich Strahlenschaden verursachen."),
        Feature(7, "Gesegnete Schläge", "Wähle eine Verbesserung für Waffenschläge oder für Kleriker-Zaubertricks."),
        Feature(10, "Göttliches Eingreifen", "Rufe begrenzt einen geeigneten Klerikerzauber ohne Zauberplatz und Materialkomponenten hervor."),
        Feature(14, "Verbesserte gesegnete Schläge", "Die gewählte Verbesserung deiner Waffenschläge oder Zaubertricks wird stärker."),
        Feature(20, "Mächtiges göttliches Eingreifen", "Dein göttliches Eingreifen kann auch einen Wunsch herbeiführen."),
    ),
    "druid": (
        Feature(1, "Zauberwirken", SPELLCASTING),
        Feature(1, "Druidisch", "Du lernst die geheime Sprache der Druiden und kannst druidische Botschaften hinterlassen."),
        Feature(1, "Urtümliche Ordnung", "Wähle entweder eine kämpferische oder eine stärker magische Ausbildung."),
        Feature(2, "Tiergestalt", "Du kannst eine erlernte Tierform annehmen. Die verfügbaren Formen wachsen mit deiner Stufe."),
        Feature(2, "Wilder Gefährte", "Du kannst einen Gefährten als Vertrauten beschwören."),
        Feature(5, "Wilde Erneuerung", "Zauberplätze und Einsätze deiner Tiergestalt können einander auffüllen."),
        Feature(7, "Elementare Wut", "Wähle eine Verbesserung für Druiden-Zaubertricks oder zusätzlichen elementaren Schaden bei Treffern."),
        Feature(15, "Verbesserte elementare Wut", "Die gewählte Wirkung deiner elementaren Wut wird stärker."),
        Feature(18, "Zaubern in Tiergestalt", "Du kannst viele Druidenzauber auch in Tiergestalt wirken."),
        Feature(20, "Erzdruide", "Deine Tiergestalt erholt sich leichter, lässt sich in Magie umwandeln und deine Alterung verlangsamt sich."),
    ),
    "fighter": (
        Feature(1, "Kampfstil", FIGHTING_STYLE),
        Feature(1, "Zweiter Wind", "Du kannst einen Einsatz verwenden, um dich als Bonusaktion zu heilen."),
        Feature(1, "Waffenmeisterschaft", WEAPON_MASTERY),
        Feature(2, "Aktionsschub", "Du erhältst für deinen Zug eine zusätzliche Aktion, mit Einschränkungen beim Zaubern."),
        Feature(2, "Taktischer Verstand", "Zweiter Wind kann eine gescheiterte Attributsprobe verbessern."),
        Feature(5, "Zusätzlicher Angriff", EXTRA_ATTACK),
        Feature(5, "Taktische Bewegung", "Beim Heilen mit Zweiter Wind kannst du dich ohne Gelegenheitsangriffe bewegen."),
        Feature(9, "Unbeugsam", "Du kannst einen misslungenen Rettungswurf mit einem Bonus aus deiner Kämpferstufe neu würfeln."),
        Feature(9, "Taktische Meisterschaft", "Du kannst passende Waffenmeisterschaften beim Angriff durch bestimmte taktische Eigenschaften ersetzen."),
        Feature(11, "Zwei zusätzliche Angriffe", "Deine Angriffsaktion erlaubt jetzt drei Angriffe."),
        Feature(13, "Studierte Angriffe", "Nach einem Fehlschlag erhältst du Vorteil beim nächsten Angriff gegen dieses Ziel."),
        Feature(13, "Weiterer Einsatz von Unbeugsam", "Unbeugsam steht dir zweimal pro langer Rast zur Verfügung."),
        Feature(17, "Verbesserte Reserven", "Aktionsschub und Unbeugsam erhalten weitere Einsätze."),
        Feature(20, "Drei zusätzliche Angriffe", "Deine Angriffsaktion erlaubt jetzt vier Angriffe."),
    ),
    "monk": (
        Feature(1, "Kampfkunst", "Deine waffenlosen Schläge und Mönchswaffen erhalten besondere Möglichkeiten und einen eigenen Schadenswürfel."),
        Feature(1, "Ungerüstete Verteidigung", "Ohne Rüstung und Schild darfst du Geschicklichkeit und Weisheit für deine Basis-RK verwenden."),
        Feature(2, "Mönchsfokus", "Fokuspunkte stehen für weitere Angriffe, Verteidigung und Bewegung zur Verfügung."),
        Feature(2, "Ungerüstete Bewegung", "Ohne Rüstung und Schild erhöht sich deine Bewegungsrate."),
        Feature(2, "Unheimlicher Stoffwechsel", "Bei Initiative kannst du begrenzt Fokuspunkte und TP zurückgewinnen."),
        Feature(3, "Angriffe abwehren", "Du kannst Schaden eines Treffers als Reaktion abfangen und unter Umständen zurücklenken."),
        Feature(4, "Langsamer Fall", "Du kannst Fallschaden mit deiner Reaktion verringern."),
        Feature(5, "Zusätzlicher Angriff", EXTRA_ATTACK),
        Feature(5, "Betäubender Schlag", "Ein Treffer kann mit einem Fokuspunkt zusätzliche Auswirkungen auf das Ziel haben."),
        Feature(6, "Verstärkte Schläge", "Du kannst bei waffenlosen Schlägen Energieschaden wählen."),
        Feature(7, "Entrinnen", "Bei passenden Geschicklichkeitsrettungswürfen nimmst du weniger oder gar keinen Schaden."),
        Feature(9, "Akrobatische Bewegung", "Du kannst dich im Zug über Flüssigkeiten und senkrechte Flächen bewegen."),
        Feature(10, "Erhöhter Fokus", "Deine grundlegenden Einsatzmöglichkeiten für Fokus werden stärker."),
        Feature(10, "Selbstwiederherstellung", "Du kannst bestimmte Zustände am Zugende abschütteln."),
        Feature(13, "Energie abwehren", "Du kannst mehr Schadensarten mit deiner Abwehrreaktion abfangen."),
        Feature(14, "Disziplinierter Überlebender", "Du wirst in allen Rettungswürfen geübt und kannst Fehlschläge mit Fokus neu würfeln."),
        Feature(15, "Vollkommener Fokus", "Bei Initiative kannst du deine Fokuspunkte bis zu einem Mindestwert ergänzen."),
        Feature(18, "Überlegene Verteidigung", "Fokus verleiht dir eine vorübergehende Resistenz gegen die meisten Schadensarten."),
        Feature(20, "Körper und Geist", "Geschicklichkeit und Weisheit steigen um je 4. Ihr dadurch zulässiges Maximum steigt auf 25."),
    ),
    "paladin": (
        Feature(1, "Handauflegen", "Nutze einen Pool für Heilung und zum Beenden von Vergiftung."),
        Feature(1, "Zauberwirken", SPELLCASTING),
        Feature(1, "Waffenmeisterschaft", WEAPON_MASTERY),
        Feature(2, "Kampfstil", FIGHTING_STYLE),
        Feature(2, "Zerschmettern des Paladins", "Du hast Divine Smite vorbereitet und kannst es begrenzt ohne Zauberplatz wirken."),
        Feature(3, "Göttliche Macht kanalisieren", "Du erhältst einen Vorrat göttlicher Macht für Wahrnehmung und Eidmerkmale."),
        Feature(5, "Zusätzlicher Angriff", EXTRA_ATTACK),
        Feature(5, "Treues Reittier", "Du erhältst Find Steed und kannst ein magisches Reittier beschwören."),
        Feature(6, "Aura des Schutzes", "Dein Charismamodifikator stärkt die Rettungswürfe von dir und nahen Verbündeten."),
        Feature(9, "Feinde bannen", "Kanalisierte göttliche Macht kann mehrere Gegner in Furcht versetzen."),
        Feature(10, "Aura des Mutes", "Deine Aura schützt dich und nahe Verbündete gegen Verängstigen."),
        Feature(11, "Strahlende Schläge", "Passende Nahkampftreffer verursachen zusätzlichen Strahlenschaden."),
        Feature(14, "Wiederherstellende Berührung", "Mit Handauflegen kannst du weitere Zustände beenden."),
        Feature(18, "Erweiterte Aura", "Deine Aura des Schutzes erfasst einen größeren Bereich."),
    ),
    "ranger": (
        Feature(1, "Zauberwirken", SPELLCASTING),
        Feature(1, "Bevorzugter Feind", "Du hast Hunter’s Mark vorbereitet und kannst es begrenzt ohne Zauberplatz wirken."),
        Feature(1, "Waffenmeisterschaft", WEAPON_MASTERY),
        Feature(2, "Geschickter Entdecker", "Du erhältst Expertise in einer Fertigkeit und zusätzliche Sprachen."),
        Feature(2, "Kampfstil", FIGHTING_STYLE),
        Feature(5, "Zusätzlicher Angriff", EXTRA_ATTACK),
        Feature(6, "Umherziehen", "Du bewegst dich ohne schwere Rüstung schneller, auch beim Klettern und Schwimmen."),
        Feature(9, "Expertise", "Wähle weitere geübte Fertigkeiten, für die dein Übungsbonus verdoppelt wird."),
        Feature(10, "Unermüdlich", "Du kannst temporäre TP gewinnen und Erschöpfung bei einer kurzen Rast abbauen."),
        Feature(13, "Unerbittliche Jagd", "Schaden beendet deine Konzentration auf Hunter’s Mark nicht mehr."),
        Feature(14, "Schleier der Natur", "Du kannst dich vorübergehend unsichtbar machen."),
        Feature(17, "Präzise Jagd", "Angriffe gegen dein mit Hunter’s Mark markiertes Ziel erhalten Vorteil."),
        Feature(18, "Wilde Sinne", "Du erhältst Blindsicht."),
        Feature(20, "Feindbezwinger", "Der Schadenswürfel von Hunter’s Mark wird größer."),
    ),
    "rogue": (
        Feature(1, "Expertise", "Zwei deiner geübten Fertigkeiten erhalten den doppelten Übungsbonus."),
        Feature(1, "Hinterhältiger Angriff", "Ein geeigneter Angriff kann einmal pro Zug zusätzlichen Schaden verursachen. Der Schaden steigt mit deiner Stufe."),
        Feature(1, "Diebessprache", "Du erlernst Diebessprache und eine weitere Sprache."),
        Feature(1, "Waffenmeisterschaft", WEAPON_MASTERY),
        Feature(2, "Raffinierte Aktion", "Du kannst dich als Bonusaktion verstecken, zurückziehen oder spurten."),
        Feature(3, "Ruhiges Zielen", "Wenn du dich nicht bewegst, kannst du dir für deinen nächsten Angriff Vorteil verschaffen."),
        Feature(5, "Listiger Schlag", "Tausche einen Teil des hinterhältigen Schadens gegen einen zusätzlichen Effekt."),
        Feature(5, "Unheimliches Ausweichen", "Du kannst den Schaden eines gesehenen Angriffs als Reaktion halbieren."),
        Feature(6, "Weitere Expertise", "Wähle zwei weitere geübte Fertigkeiten für Expertise."),
        Feature(7, "Entrinnen", "Bei passenden Geschicklichkeitsrettungswürfen nimmst du weniger oder gar keinen Schaden."),
        Feature(7, "Verlässliches Talent", "Bei geübten Attributsproben zählt ein niedriger W20-Wurf mindestens als 10."),
        Feature(11, "Verbesserter listiger Schlag", "Du kannst zwei Effekte in einem listigen Schlag kombinieren."),
        Feature(14, "Tückische Schläge", "Deine listigen Schläge erhalten stärkere zusätzliche Effekte."),
        Feature(15, "Schlüpfriger Verstand", "Du wirst in Weisheits- und Charismarettungswürfen geübt."),
        Feature(18, "Schwer zu fassen", "Solange du handlungsfähig bist, erhalten Angriffe gegen dich keinen Vorteil."),
        Feature(20, "Glücksgriff", "Du kannst einen misslungenen W20-Wurf begrenzt in eine gewürfelte 20 verwandeln."),
    ),
    "sorcerer": (
        Feature(1, "Zauberwirken", SPELLCASTING),
        Feature(1, "Angeborene Magie", "Du kannst deine Zauberkraft kurzzeitig verstärken und eigene Zauberangriffe mit Vorteil ausführen."),
        Feature(2, "Quelle der Magie", "Zaubereipunkte und Zauberplätze lassen sich für deine Magie einsetzen oder ineinander umwandeln."),
        Feature(2, "Metamagie", "Wähle Möglichkeiten, die Wirkung deiner Zauber mit Zaubereipunkten zu verändern."),
        Feature(5, "Magische Erholung", "Du kannst nach einer kurzen Rast begrenzt Zaubereipunkte zurückgewinnen."),
        Feature(7, "Verkörperte Magie", "Du kannst deine angeborene Magie mit Punkten erneuern und Metamagieoptionen leichter kombinieren."),
        Feature(10, "Weitere Metamagie", "Wähle zusätzliche Metamagieoptionen."),
        Feature(17, "Zusätzliche Metamagieoptionen", "Deine Auswahl an Metamagie wächst erneut."),
        Feature(20, "Arkane Apotheose", "Während deiner angeborenen Magie kannst du begrenzt kostenlose Metamagie einsetzen."),
    ),
    "warlock": (
        Feature(1, "Schaurige Anrufungen", "Wähle Verbesserungen aus der Anrufungsliste des Hexenmeisters."),
        Feature(1, "Paktmagie", "Du verwendest eigene Paktplätze, die sich bei kurzer und langer Rast regenerieren."),
        Feature(2, "Magischer Kniff", "Du kannst einen Teil deiner Paktplätze außerhalb einer Rast zurückgewinnen."),
        Feature(9, "Kontakt zum Patron", "Du kannst deinen Patron durch einen vorbereiteten Kontaktzauber befragen."),
        Feature(11, "Mystisches Arkanum – Grad 6", "Wähle einen Zauber des 6. Grads für einen eigenen täglichen Einsatz."),
        Feature(13, "Mystisches Arkanum – Grad 7", "Wähle zusätzlich einen Zauber des 7. Grads für einen eigenen täglichen Einsatz."),
        Feature(15, "Mystisches Arkanum – Grad 8", "Wähle zusätzlich einen Zauber des 8. Grads für einen eigenen täglichen Einsatz."),
        Feature(17, "Mystisches Arkanum – Grad 9", "Wähle zusätzlich einen Zauber des 9. Grads für einen eigenen täglichen Einsatz."),
        Feature(20, "Meister der Paktmagie", "Dein magischer Kniff stellt alle verbrauchten Paktplätze wieder her."),
    ),
    "wizard": (
        Feature(1, "Zauberwirken", "Du führst ein Zauberbuch und bereitest Magierzauber daraus vor."),
        Feature(1, "Ritualkunst", "Du kannst passende Zauber aus deinem Zauberbuch als Ritual wirken."),
        Feature(1, "Arkane Erholung", "Nach einer kurzen Rast kannst du begrenzt verbrauchte Zauberplätze zurückgewinnen."),
        Feature(2, "Gelehrsamkeit", "Wähle eine passende geübte Wissensfertigkeit für Expertise."),
        Feature(5, "Zauber einprägen", "Nach kurzer Rast kannst du einen vorbereiteten Zauber aus deinem Zauberbuch austauschen."),
        Feature(18, "Zaubermeisterschaft", "Wähle zwei geeignete Zauber niedriger Grade, die du ohne Verbrauch eines Platzes wirken kannst."),
        Feature(20, "Signaturzauber", "Zwei gewählte Zauber des 3. Grads sind dauerhaft vorbereitet und haben einen kostenlosen Einsatz pro Rast."),
    ),
}


SUBCLASS_FEATURES = {
    "berserker": (
        Feature(3, "Raserei", "Der erste passende Treffer nach einem rücksichtslosen Angriff im Rausch verursacht Zusatzschaden."),
        Feature(6, "Furchtloser Rausch", "Im Rausch bist du gegen Verängstigen und Bezaubern geschützt."),
        Feature(10, "Vergeltung", "Du kannst als Reaktion auf einen Treffer im Nahkampf zurückschlagen."),
        Feature(14, "Einschüchternde Präsenz", "Du kannst mehrere erreichbare Gegner in Furcht versetzen."),
    ),
    "lore": (
        Feature(3, "Zusätzliche Fertigkeiten", "Wähle drei weitere Fertigkeiten, in denen du geübt wirst."),
        Feature(3, "Schneidende Worte", "Mit bardischer Inspiration kannst du als Reaktion einen gegnerischen Wurf verschlechtern."),
        Feature(6, "Magische Entdeckungen", "Bereite zwei passende Zauber aus weiteren Klassenlisten vor."),
        Feature(14, "Unvergleichliches Können", "Du kannst Inspiration für eine eigene misslungene Attributsprobe oder einen misslungenen Angriff einsetzen."),
    ),
    "life": (
        Feature(3, "Domänenzauber des Lebens", "Die festgelegten Zauber deiner Domäne sind ab den jeweiligen Klerikerstufen immer vorbereitet."),
        Feature(3, "Jünger des Lebens", "Deine Heilzauber mit Zauberplatz stellen zusätzliche TP wieder her."),
        Feature(3, "Leben bewahren", "Kanalisierte göttliche Macht verteilt Heilung an schwer verwundete Kreaturen."),
        Feature(6, "Gesegneter Heiler", "Wenn ein geeigneter Zauber andere heilt, erhältst du selbst TP zurück."),
        Feature(17, "Höchste Heilung", "Verwende bei deinen Heilzaubern mit Zauberplatz den Höchstwert der Heilwürfel."),
    ),
    "land": (
        Feature(3, "Zauber des Landes", "Wähle bei langer Rast ein Gelände für die immer vorbereiteten Zauber des Zirkels."),
        Feature(3, "Hilfe des Landes", "Mit einem Einsatz der Tiergestalt kannst du gleichzeitig schaden und heilen."),
        Feature(6, "Natürliche Erholung", "Du kannst begrenzt Zauberplätze nach kurzer Rast wiederherstellen und einen Zirkelzauber ohne Platz wirken."),
        Feature(10, "Schutz der Natur", "Du wirst gegen Vergiftung immun und erhältst eine zum Gelände passende Resistenz."),
        Feature(14, "Zuflucht der Natur", "Ein schützendes Gebiet bietet Deckung und passende Resistenz für deine Verbündeten."),
    ),
    "champion": (
        Feature(3, "Verbesserter kritischer Treffer", "Deine geeigneten Angriffswürfe treffen bereits bei einer natürlichen 19 kritisch."),
        Feature(3, "Herausragender Athlet", "Du erhältst Vorteil auf Initiative und Athletik. Nach einem kritischen Treffer kannst du dich bewegen."),
        Feature(7, "Weiterer Kampfstil", "Wähle ein weiteres Kampfstil-Talent."),
        Feature(10, "Heroischer Krieger", "Zu Beginn eines Kampfzugs kannst du fehlende heroische Inspiration erhalten."),
        Feature(15, "Überlegener kritischer Treffer", "Die Spanne für deine kritischen Treffer erweitert sich auf natürliche 18 bis 20."),
        Feature(18, "Überlebenskünstler", "Du erholst dich als schwer verwundeter Kämpfer leichter und erhältst Vorteile bei Todesrettungswürfen."),
    ),
    "open-hand": (
        Feature(3, "Technik der offenen Hand", "Ein Treffer aus deinem Schlaghagel kann zusätzliche Bewegung, Kontrolle oder eine Reaktionssperre auslösen."),
        Feature(6, "Ganzheit des Körpers", "Du kannst dich selbst als Bonusaktion heilen."),
        Feature(11, "Flinker Schritt", "Nach einer anderen Bonusaktion kannst du die schnelle Bewegung deines Mönchsfokus nutzen."),
        Feature(17, "Bebende Handfläche", "Ein Treffer kann eine Wirkung vorbereiten, die du später für massiven Schaden auslösen kannst."),
    ),
    "devotion": (
        Feature(3, "Eidzauber der Hingabe", "Die festgelegten Zauber deines Eides sind auf den zugehörigen Stufen vorbereitet."),
        Feature(3, "Heilige Waffe", "Göttliche Macht verstärkt deine Angriffe mit einer Waffe."),
        Feature(7, "Aura der Hingabe", "Deine Aura schützt dich und deine Verbündeten vor Bezaubern."),
        Feature(15, "Schützendes Zerschmettern", "Divine Smite kann deinen Verbündeten in der Aura vorübergehend Deckung verschaffen."),
        Feature(20, "Heiliger Nimbus", "Deine Aura kann Gegner mit Strahlenschaden treffen und dich besonders vor Untoten und Unholden schützen."),
    ),
    "hunter": (
        Feature(3, "Wissen des Jägers", "Bei einem mit Hunter’s Mark markierten Ziel erkennst du Schadensresistenzen, Immunitäten und Schwächen."),
        Feature(3, "Beute des Jägers", "Wähle einen Vorteil gegen geeignete Gegnergruppen oder bereits verwundete Ziele."),
        Feature(7, "Verteidigungstaktik", "Wähle eine Verteidigung gegen Gelegenheitsangriffe oder wiederholte Angriffe derselben Kreatur."),
        Feature(11, "Überlegene Jagd", "Der Zusatzschaden von Hunter’s Mark kann ein weiteres Ziel in der Nähe treffen."),
        Feature(15, "Überlegene Verteidigung", "Nach erhaltenem Schaden kannst du vorübergehend Resistenz gegen seine Schadensarten gewinnen."),
    ),
    "thief": (
        Feature(3, "Flinke Hände", "Nutze deine Bonusaktion für Fingerfertigkeit oder passende Gegenstände."),
        Feature(3, "Kletterkünstler", "Du kletterst schneller und kannst Geschicklichkeit für die Sprungweite einsetzen."),
        Feature(9, "Überlegene Heimlichkeit", "Ein neuer Effekt des listigen Schlags kann deine Tarnung beim Angriff bewahren."),
        Feature(13, "Magische Gegenstände bedienen", "Du kannst mit bestimmten magischen Gegenständen besser umgehen und Zauberschriftrollen verwenden."),
        Feature(17, "Reflexe des Diebes", "In der ersten Kampfrunde erhältst du einen zusätzlichen Zug."),
    ),
    "draconic": (
        Feature(3, "Drakonische Widerstandskraft", "Dein TP-Maximum und deine mögliche ungerüstete RK verbessern sich."),
        Feature(3, "Drakonische Zauber", "Weitere Zauber sind auf festgelegten Stufen immer vorbereitet."),
        Feature(6, "Elementare Affinität", "Ein gewähltes Element gibt dir Resistenz und verstärkt passende Zauberschäden."),
        Feature(14, "Drachenflügel", "Du kannst vorübergehend magische Flügel mit Flugbewegung erschaffen."),
        Feature(18, "Drachengefährte", "Du kannst einen Drachengeist besonders zuverlässig als Verbündeten beschwören."),
    ),
    "fiend": (
        Feature(3, "Zauber des Unholds", "Weitere Patronzauber sind auf festgelegten Stufen immer vorbereitet."),
        Feature(3, "Segen des Dunklen", "Wenn geeignete Gegner auf 0 TP fallen, erhältst du temporäre TP."),
        Feature(6, "Glück des Dunklen", "Du kannst einen eigenen Attributswurf oder Rettungswurf mit einem Zusatzwürfel verbessern."),
        Feature(10, "Unhold-Resistenz", "Nach einer Rast kannst du eine Schadensresistenz wählen."),
        Feature(14, "Durch die Hölle schleudern", "Ein Treffer kann dein Ziel vorübergehend verbannen und psychisch schädigen."),
    ),
    "evocation": (
        Feature(3, "Gelehrter der Hervorrufung", "Du ergänzt passende Hervorrufungszauber in deinem Zauberbuch, auch wenn du höhere Grade erreichst."),
        Feature(3, "Wirksame Zaubertricks", "Deine schadensverursachenden Zaubertricks können auch bei Fehlschlägen oder erfolgreichen Rettungswürfen Teilschaden verursachen."),
        Feature(6, "Zauber formen", "Bei geeigneten Flächenzaubern der Hervorrufung kannst du ausgewählte Kreaturen vor der Wirkung schützen."),
        Feature(10, "Verstärkte Hervorrufung", "Ein Schadenswurf eines geeigneten Magierzaubers erhält deinen Intelligenzmodifikator."),
        Feature(14, "Überladen", "Du kannst geeignete Zauber mit maximalem Schaden wirken. Wiederholung vor der Rast hat einen Preis."),
    ),
    "battle-master": (
        Feature(3, "Kampfüberlegenheit", "Wähle taktische Manöver, die du mit Überlegenheitswürfeln einsetzt."),
        Feature(3, "Schüler der Kriegskunst", "Deine Ausbildung gibt dir zusätzliche Übung in einer Fertigkeit und mit einem Werkzeug."),
        Feature(7, "Kenne deinen Feind", "Du kannst die Schadensresistenzen, Immunitäten und Schwächen eines Gegners erkennen."),
        Feature(10, "Verbesserte Kampfüberlegenheit", "Deine Überlegenheitswürfel werden zu W10."),
        Feature(15, "Unnachgiebig", "Du kannst begrenzt ein Manöver mit einem kleineren Würfel ausführen und deinen Vorrat behalten."),
        Feature(18, "Meisterhafte Kampfüberlegenheit", "Deine Überlegenheitswürfel werden zu W12."),
    ),
    "moon": (
        Feature(3, "Mondgestalten", "Deine Tiergestalt erhält stärkere Formen und bessere defensive Werte."),
        Feature(3, "Zauber des Mondzirkels", "Die Zirkelzauber sind immer vorbereitet und lassen sich auch in Tiergestalt wirken."),
        Feature(6, "Verbesserte Mondgestalten", "Deine Tierangriffe können Strahlenschaden verursachen, und Konstitutionsrettungswürfe erhalten einen Bonus."),
        Feature(10, "Mondlichtschritt", "Du kannst dich als Bonusaktion teleportieren und deinen nächsten Angriff verbessern."),
        Feature(14, "Mondgestalt", "Tierangriffe erhalten zusätzlichen Strahlenschaden. Der Mondlichtschritt kann eine weitere Kreatur mitnehmen."),
    ),
    "bladesinger": (
        Feature(3, "Ausbildung in Kampf und Gesang", "Deine Ausbildung umfasst Waffen und eine zusätzliche Fertigkeit."),
        Feature(3, "Klingengesang", "Du aktivierst eine magische Kampfhaltung, die Bewegung, Verteidigung und Konzentration stärkt."),
        Feature(6, "Zusätzlicher Angriff", "Du kannst zweimal angreifen und einen dieser Angriffe durch einen passenden Magier-Zaubertrick ersetzen."),
        Feature(10, "Lied der Verteidigung", "Während des Klingengesangs kannst du einen Zauberplatz für eine Reaktion gegen erlittenen Schaden einsetzen."),
        Feature(14, "Lied des Sieges", "Im Klingengesang kannst du nach einem passenden Zauber mit einer Bonusaktion einen Waffenangriff ausführen."),
    ),
}

# Additional options published for the 2024 rules, alongside the SRD subclasses.
ADDITIONAL_SUBCLASSES = {
    "fighter": (("battle-master", "Battle Master"),),
    "druid": (("moon", "Circle of the Moon"),),
    "wizard": (("bladesinger", "Bladesinger"),),
}


def ability_improvement_available(class_code: str, level: int) -> bool:
    return class_code in CLASS_FEATURES and (
        level in (4, 8, 12, 16, 19) or (class_code == "fighter" and level in (6, 14))
        or (class_code == "rogue" and level == 10)
    )


def features_view(class_code: str, subclass_code: str | None, level: int) -> list[dict]:
    result = []
    for source, code, entries in (
        ("class", class_code, CLASS_FEATURES.get(class_code, ())),
        ("subclass", subclass_code, SUBCLASS_FEATURES.get(subclass_code, ())),
    ):
        for index, feature in enumerate(entries):
            if feature.level <= level:
                result.append({"id": f"{source}:{code}:{index}", "source": source, "level": feature.level,
                               "name": feature.title, "description": feature.description})
    for milestone in range(1, level + 1):
        if ability_improvement_available(class_code, milestone):
            epic = milestone == 19
            result.append({"id": f"class:{class_code}:feat:{milestone}", "source": "class", "level": milestone,
                           "name": "Epische Gabe" if epic else "Attributsverbesserung oder Talent",
                           "description": "Wähle eine epische Gabe oder ein anderes Talent, dessen Voraussetzungen du erfüllst."
                           if epic else "Du erhältst eine Attributsverbesserung oder ein anderes Talent, dessen Voraussetzungen du erfüllst."})
    return sorted(result, key=lambda feature: (feature["level"], feature["source"]))


def progression_values(class_code: str, level: int) -> dict[str, str]:
    if not 1 <= level <= 20:
        return {}
    if class_code == "rogue":
        return {"Hinterhältiger Angriff": f"{(level + 1) // 2}W6"}
    if class_code == "bard":
        size = 6 + 2 * sum(level >= milestone for milestone in (5, 10, 15))
        return {"Bardischer Inspirationswürfel": f"W{size}"}
    if class_code == "monk":
        size = 6 + 2 * sum(level >= milestone for milestone in (5, 11, 17))
        return {"Kampfkunstwürfel": f"W{size}", "Fokuspunkte": str(level) if level >= 2 else "0"}
    if class_code == "warlock":
        slots = 1 + sum(level >= milestone for milestone in (2, 11, 17))
        rank = min(5, (level + 1) // 2)
        return {"Paktplätze": f"{slots} × Grad {rank}"}
    return {}
