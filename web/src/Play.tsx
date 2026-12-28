import { useState, type FormEvent } from "react";
import { api, errorMessage, type CharacterSheet, type LibraryEntry } from "./api";
import { Alert, EmptyState } from "./ui";

export type RunAction = (action: string, payload: object, expectedRevision?: number) => Promise<boolean>;

export const conditionNames: Record<string, string> = {
  blinded: "Blind", charmed: "Bezaubert", deafened: "Taub", frightened: "Verängstigt",
  grappled: "Gepackt", incapacitated: "Handlungsunfähig", invisible: "Unsichtbar", paralyzed: "Gelähmt",
  petrified: "Versteinert", poisoned: "Vergiftet", prone: "Liegend", restrained: "Festgesetzt",
  stunned: "Betäubt", unconscious: "Bewusstlos",
};

export const itemRequestStatuses = { pending: "Offen", approved: "Freigegeben", denied: "Abgelehnt" };

export function Actions({ sheet, run, busy }: { sheet: CharacterSheet; run: RunAction; busy: boolean }) {
  const [condition, setCondition] = useState("");
  const [confirmRest, setConfirmRest] = useState(false);
  const hitDice = sheet.play.hitDice;
  const remainingDice = hitDice?.remaining ?? 0;
  const hasConstitution = sheet.abilities.constitution !== undefined;
  const shortRestBlocked = sheet.hp.current < sheet.play.shortRestMinimumHp;
  const canSpendDice = remainingDice > 0 && hasConstitution && !shortRestBlocked;

  function numberAction(event: FormEvent<HTMLFormElement>, action: string, key: string) {
    event.preventDefault();
    const form = event.currentTarget;
    void run(action, { [key]: Number(new FormData(form).get(key)) });
  }

  return <div className="sheet-detail-grid">
    <section className="panel">
      <h2 className="section-title">Temporäre TP und Schaden</h2>
      <form className="inline-form" onSubmit={(event) => numberAction(event, "temp_hp", "value")}>
        <label>Temporäre TP<input key={sheet.play.tempHp} type="number" name="value" defaultValue={sheet.play.tempHp}
          min={0} max={9999} required disabled={busy} /></label>
        <button className="button secondary" disabled={busy}>Übernehmen</button>
      </form>
      <form className="inline-form" onSubmit={(event) => numberAction(event, "damage", "quantity")}>
        <label>Schaden<input type="number" name="quantity" min={1} max={9999} required disabled={busy} /></label>
        <button className="button secondary" disabled={busy}>Schaden anwenden</button>
      </form>
      <h2 className="section-title action-section-title">Zustände</h2>
      <ul className="conditions">
        {sheet.play.conditions.map((key) => <li key={key}>
          <button type="button" className="button secondary" disabled={busy} aria-label={`${conditionNames[key]} entfernen`}
            onClick={() => void run("condition", { condition: key, enabled: false })}>{conditionNames[key]} ×</button>
        </li>)}
      </ul>
      <form className="inline-form" onSubmit={(event) => {
        event.preventDefault();
        void run("condition", { condition, enabled: true }).then((ok) => { if (ok) setCondition(""); });
      }}>
        <label>Zustand<select value={condition} onChange={(event) => setCondition(event.target.value)} required>
          <option value="">Auswählen</option>
          {Object.entries(conditionNames).filter(([key]) => !sheet.play.conditions.includes(key))
            .map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        </select></label>
        <button className="button secondary" disabled={busy || !condition}>Hinzufügen</button>
      </form>
    </section>
    <section className="panel">
      <h2 className="section-title">Würfeln</h2>
      <form className="inline-form" onSubmit={(event) => {
        event.preventDefault();
        void run("roll", { expression: new FormData(event.currentTarget).get("expression") });
      }}>
        <label>Würfelausdruck<input name="expression" defaultValue="1d20" maxLength={16} required /></label>
        <button className="button primary" disabled={busy}>Würfeln</button>
      </form>
      <h2 className="section-title action-section-title">Rast</h2>
      <p className="source-note" id="hit-dice-hint">
        {shortRestBlocked ? "Für eine kurze Rast brauchst du zu Beginn mindestens 1 TP."
          : hitDice === null ? "Für diese Klasse fehlt die Zuordnung der Trefferwürfel."
          : !hasConstitution ? "Für die Heilung mit Trefferwürfeln fehlt der Konstitutionswert."
          : `${remainingDice} W${hitDice.sides} verfügbar`}
      </p>
      <form className="inline-form" onSubmit={(event) => numberAction(event, "short_rest", "dice")}>
        {canSpendDice && <label>Trefferwürfel einsetzen<input key={remainingDice} type="number" name="dice"
          min={0} max={remainingDice} defaultValue={0} aria-describedby="hit-dice-hint" required /></label>}
        <button className="button secondary" disabled={busy || shortRestBlocked}>
          {canSpendDice || shortRestBlocked ? "Kurze Rast" : "Kurze Rast ohne Trefferwürfel"}
        </button>
      </form>
      {confirmRest ? <div className="form-actions">
        <button className="button primary" type="button" disabled={busy} onClick={() => {
          void run("long_rest", {}).then((ok) => { if (ok) setConfirmRest(false); });
        }}>Lange Rast ausführen</button>
        <button className="button secondary" type="button" onClick={() => setConfirmRest(false)}>Abbrechen</button>
      </div> : <button className="button secondary" type="button" disabled={busy} onClick={() => setConfirmRest(true)}>Lange Rast</button>}
    </section>
  </div>;
}

type CatalogMatch = LibraryEntry & { level?: number; description?: string | null };

export function CharacterCatalog({ path, run, busy, kind, canAssign = false }: {
  path: string; run: RunAction; busy: boolean; kind: "items" | "spells"; canAssign?: boolean;
}) {
  const [results, setResults] = useState<CatalogMatch[]>();
  const [selected, setSelected] = useState("");
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const isItem = kind === "items";
  const record = results?.find((entry) => entry.id === selected);

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = String(new FormData(event.currentTarget).get("query"));
    setSearching(true);
    setError("");
    try {
      const filter = isItem ? "" : "&kind=spells";
      setResults(await api(`${path}/catalog?q=${encodeURIComponent(query)}${filter}`));
      setSelected("");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setSearching(false);
    }
  }

  return <section className="panel">
    <h2 className="section-title">{isItem ? "Gegenstand anfragen" : "Zauberkatalog"}</h2>
    <form className="inline-form" onSubmit={search}>
      <label>Katalog durchsuchen<input name="query" type="search" minLength={2} maxLength={80} required /></label>
      <button className="button secondary" disabled={busy || searching}>Suchen</button>
    </form>
    {error && <Alert>{error}</Alert>}
    {results?.length === 0 && <EmptyState>Keine Treffer im Katalog.</EmptyState>}
    {!!results?.length && <form className="inline-form" onSubmit={(event) => {
      event.preventDefault();
      if (!selected || busy || searching) return;
      if (isItem) {
        const quantity = Number(new FormData(event.currentTarget).get("quantity"));
        void run("request_item", { itemId: selected, quantity });
      } else if (canAssign) {
        void run("assign_spell", { spellId: selected }).then((success) => { if (success) setSelected(""); });
      }
    }}>
      <label>{isItem ? "Gegenstand" : "Zauber"}<select aria-label={isItem ? "Gegenstand" : "Zauber"}
        value={selected} disabled={busy || searching} onChange={(event) => setSelected(event.target.value)} required>
        <option value="">Auswählen</option>
        {results.map((result) => <option key={result.id} value={result.id}>
          {result.name}{result.fromSharedCatalog ? " · gemeinsam" : ""}
        </option>)}
      </select></label>
      {isItem && <label className="quantity">Menge<input type="number" name="quantity" defaultValue={1}
        min={1} max={999} required /></label>}
      {(isItem || canAssign) && <button className="button primary" disabled={busy || searching || !selected}>
        {isItem ? "Anfragen" : "Zauber zuordnen"}
      </button>}
    </form>}
    {!isItem && record && <div className="spell-content">
      <p className="source-note">{record.level === 0 ? "Zaubertrick" : `Grad ${record.level}`}</p>
      {record.description && <p>{record.description}</p>}
    </div>}
  </section>;
}

export function SlotControls({ sheet, run, busy }: { sheet: CharacterSheet; run: RunAction; busy: boolean }) {
  const active = sheet.play.slots.filter(({ maximum }) => maximum > 0);
  return <div className="slot-summary">
    <h3>Zauberplätze</h3>
    {active.length ? <ul className="slot-controls">
      {active.map(({ level, maximum, remaining }) => <li key={level}>
        <span>Grad {level}</span><strong>{remaining} / {maximum}</strong>
        {sheet.canEditHp && <div>
          <button type="button" className="button secondary" aria-label={`Grad ${level}: Platz verbrauchen`}
            disabled={busy || remaining <= 0} onClick={() => void run("spend_slot", { level })}>−</button>
          <button type="button" className="button secondary" aria-label={`Grad ${level}: Verbrauch korrigieren`}
            disabled={busy || remaining >= maximum} onClick={() => void run("restore_slot", { level })}>+</button>
        </div>}
      </li>)}
    </ul> : <EmptyState>Für diesen Charakter sind keine Zauberplätze hinterlegt.</EmptyState>}
    {sheet.campaign.role === "DM" && sheet.active && <details className="slot-override">
      <summary>Platzlimits bearbeiten</summary>
      <form onSubmit={(event) => {
        event.preventDefault();
        const values = new FormData(event.currentTarget);
        void run("slot_override", { limits: sheet.play.slots.map(({ level }) => Number(values.get(String(level)))) });
      }}>
        <div className="override-grid" key={sheet.play.slots.map(({ maximum }) => maximum).join(",")}>
          {sheet.play.slots.map(({ level, maximum }) => <label key={level}>Grad {level}
            <input name={String(level)} type="number" min={0} max={2147483647} defaultValue={maximum} required />
          </label>)}
        </div>
        <div className="form-actions">
          <button className="button primary" disabled={busy}>Platzlimits speichern</button>
          {sheet.slotOverride && <button className="button secondary" type="button" disabled={busy}
            onClick={() => void run("slot_override", { limits: null })}>Klassenwerte verwenden</button>}
        </div>
      </form>
    </details>}
  </div>;
}
