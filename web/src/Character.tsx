import {
  Activity, Backpack, ChevronDown, Footprints, Heart, History, Map, Shield, Sparkles, Swords,
} from "lucide-react";
import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";
import { api, ApiError, errorMessage, type CharacterSheet as Sheet, type Health, type SignedIn } from "./api";
import { Alert, BackLink, EmptyState, formatDate, Loading, useResource } from "./ui";
import { Actions, conditionNames, InventoryRequestForm, itemRequestStatuses, SlotControls, type RunAction } from "./Play";

const abilityNames = {
  strength: ["Stärke", "STÄ"], dexterity: ["Geschicklichkeit", "GES"], constitution: ["Konstitution", "KON"],
  intelligence: ["Intelligenz", "INT"], wisdom: ["Weisheit", "WEI"], charisma: ["Charisma", "CHA"],
};
const skillNames = {
  acrobatics: "Akrobatik", animal_handling: "Mit Tieren umgehen", arcana: "Arkane Kunde", athletics: "Athletik",
  deception: "Täuschen", history: "Geschichte", insight: "Motiv erkennen", intimidation: "Einschüchtern",
  investigation: "Nachforschungen", medicine: "Heilkunde", nature: "Naturkunde", perception: "Wahrnehmung",
  performance: "Auftreten", persuasion: "Überzeugen", religion: "Religion", sleight_of_hand: "Fingerfertigkeit",
  stealth: "Heimlichkeit", survival: "Überleben",
};
const categoryNames: Record<string, string> = {
  armor: "Rüstung", weapon: "Waffe", replenishable: "Verbrauchsgut", tool: "Werkzeug", other: "Sonstiges",
};
const sections = [
  { label: "Übersicht", icon: Activity }, { label: "Inventar", icon: Backpack },
  { label: "Zauber", icon: Sparkles }, { label: "Aktionen", icon: Swords }, { label: "Verlauf", icon: History },
];

function signed(value: number | undefined): string {
  return value === undefined ? "–" : `${value >= 0 ? "+" : ""}${value}`;
}

function HealthPanel({ sheet, csrf, path, onUpdate }: {
  sheet: Sheet; csrf: string; path: string; onUpdate: (hp: Health) => void;
}) {
  const [draft, setDraft] = useState("");
  const [expected, setExpected] = useState<number>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const operation = useRef<{ id: string; value: number; revision: number } | null>(null);
  const { hp } = sheet;
  const value = Number(draft);
  const valid = draft !== "" && Number.isInteger(value) && value >= 0 && value <= hp.maximum && value !== hp.current;

  function startEdit() {
    setDraft(String(hp.current));
    setExpected(hp.revision);
    setError("");
    setNotice("");
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !valid || expected === undefined) return;
    if (operation.current?.value !== value || operation.current.revision !== expected) {
      operation.current = { id: crypto.randomUUID(), value, revision: expected };
    }
    setError("");
    setBusy(true);
    try {
      const updated = await api<Health>(`${path}/hp`, {
        method: "PATCH", csrf, body: { current: value, expectedRevision: expected, operationId: operation.current.id },
      });
      operation.current = null;
      onUpdate(updated);
      setExpected(undefined);
      setNotice("Trefferpunkte gespeichert.");
    } catch (failure) {
      if (failure instanceof ApiError && failure.code === "revision_conflict" && failure.details?.hp) {
        onUpdate(failure.details.hp);
        operation.current = null;
        setExpected(undefined);
        setError("Die Charakterdaten wurden in einem anderen Tab oder durch eine andere Person geändert. Prüfe den aktuellen Stand.");
      } else {
        setError(errorMessage(failure));
      }
    } finally {
      setBusy(false);
    }
  }

  return <section className="health-panel" aria-labelledby="health-heading">
    <h2 id="health-heading"><Heart size={20} /> Trefferpunkte</h2>
    <p className="health-total"><strong>{hp.current}</strong><span> / {hp.maximum}</span></p>
    <progress max={hp.maximum} value={hp.current} aria-label="Aktuelle Trefferpunkte" />
    {sheet.play.tempHp > 0 && <p className="source-note">+{sheet.play.tempHp} temporäre TP</p>}
    {sheet.play.conditions.length > 0 && <p className="source-note">{sheet.play.conditions.map((key) => conditionNames[key]).join(" · ")}</p>}
    {expected !== undefined && sheet.canEditHp ? <form onSubmit={save} className="hp-form">
      <label>Neue Trefferpunkte<input autoFocus type="number" inputMode="numeric" min={0} max={hp.maximum} step={1}
        value={draft} onChange={(event) => setDraft(event.target.value)} required /></label>
      <div className="form-actions">
        <button className="button primary" disabled={!valid || busy}>{busy ? "Speichert …" : "Speichern"}</button>
        <button type="button" className="button secondary" disabled={busy} onClick={() => {
          setExpected(undefined); setError(""); operation.current = null;
        }}>Abbrechen</button>
      </div>
    </form> : sheet.canEditHp && <button className="button secondary hp-button" onClick={startEdit}>Trefferpunkte ändern</button>}
    {error && <Alert>{error}</Alert>}
    {notice && <p className="inline-notice" role="status">{notice}</p>}
  </section>;
}

function StatRows({ entries }: { entries: [string, string][] }) {
  return <dl className="stat-rows">{entries.map(([label, value]) => <div key={label}>
    <dt>{label}</dt><dd>{value}</dd>
  </div>)}</dl>;
}

function Overview({ sheet }: { sheet: Sheet }) {
  return <>
    <div className="quick-stats">
      {[
        { name: "Basis-RK", value: sheet.baseAc, icon: Shield },
        { name: "Initiative", value: sheet.initiative === null ? null : signed(sheet.initiative), icon: Swords },
        { name: "Bewegungsrate", value: sheet.speed, icon: Footprints },
        { name: "Erfahrung", value: sheet.experience?.toLocaleString("de-DE"), icon: Sparkles },
      ].map(({ name, value, icon: Icon }) => <div key={name}>
        <Icon size={18} /><span>{name}</span><strong>{value ?? "–"}</strong>
      </div>)}
    </div>
    <section className="panel attributes">
      <h2 className="section-title">Attribute</h2>
      <div className="ability-grid">
        {Object.entries(abilityNames).map(([code, [label, short]]) => <div className="ability" key={code}>
          <span title={label}>{short}<span className="sr-only"> {label}</span></span>
          <strong>{sheet.abilities[code]?.score ?? "–"}</strong>
          <small aria-label={`Modifikator ${signed(sheet.abilities[code]?.modifier)}`}>{signed(sheet.abilities[code]?.modifier)}</small>
        </div>)}
      </div>
    </section>
    <div className="sheet-detail-grid">
      <section className="panel">
        <h2 className="section-title">Fertigkeiten</h2>
        <StatRows entries={Object.entries(skillNames).map(([key, label]) => [label, signed(sheet.skills[key])])} />
      </section>
      <section className="panel">
        <h2 className="section-title">Rettungswürfe</h2>
        <StatRows entries={Object.entries(abilityNames).map(([key, [label]]) => [label, signed(sheet.savingThrows[key])])} />
        <p className="source-note">Fertigkeiten, Rettungswürfe und Basis-RK stammen aus dem Legacy-Bestand.</p>
      </section>
    </div>
  </>;
}

function Inventory({ sheet, run, busy, path }: { sheet: Sheet; run: RunAction; busy: boolean; path: string }) {
  return <><div className="sheet-detail-grid">
    {[true, false].map((equipped) => {
      const entries = sheet.items.filter((item) => item.equipped === equipped);
      return <section className="panel" key={String(equipped)}><h2 className="section-title">{equipped ? "Ausgerüstet" : "Inventar"}</h2>
        {entries.length === 0 ? <EmptyState>Keine Einträge.</EmptyState> : <ul className="item-list">
          {entries.map((item) => <li key={item.id}>
            <div className="item-data"><strong>{item.name}</strong><small>{categoryNames[item.category] ?? item.category}</small>
              {sheet.canEditHp && <details className="inventory-edit">
                <summary>Stapel ändern</summary>
                <form className="inline-form" onSubmit={(event) => {
                  event.preventDefault();
                  const form = new FormData(event.currentTarget);
                  void run(String(form.get("action")), { stackId: item.id, quantity: Number(form.get("quantity")) });
                }}>
                  <label>Aktion<select name="action">
                    {equipped ? <option value="unequip">Ablegen</option> : <>
                      {(item.category === "weapon" || item.category === "armor") && <option value="equip">Ausrüsten</option>}
                      {item.category === "replenishable" && <option value="consume">Verbrauchen</option>}
                      <option value="remove_item">Entfernen</option>
                    </>}
                  </select></label>
                  <label className="quantity">Menge<input name="quantity" type="number" min={1}
                    max={Math.min(999, item.quantity)} defaultValue={1} required /></label>
                  <button className="button secondary" disabled={busy}>Übernehmen</button>
                </form>
              </details>}
            </div>
            <span aria-label={`Menge ${item.quantity}`}>×{item.quantity}</span>
          </li>)}
        </ul>}
      </section>;
    })}
  </div>
    {sheet.canEditHp && <InventoryRequestForm path={path} run={run} busy={busy} />}
    {!!sheet.play.requests.length && <section className="panel"><h2 className="section-title">Gegenstandsanfragen</h2>
      <ul className="item-list">{sheet.play.requests.map((request) => <li key={request.id}>
        <strong>{request.quantity} × {request.itemName}</strong><span>{itemRequestStatuses[request.status]}</span>
      </li>)}</ul>
    </section>}
  </>;
}

function Spells({ sheet, run, busy }: { sheet: Sheet; run: RunAction; busy: boolean }) {
  return <section className="panel">
    <h2 className="section-title">Zauberliste</h2>
    <SlotControls sheet={sheet} run={run} busy={busy} />
    {sheet.spells.length === 0 ? <EmptyState>Für diesen Charakter sind keine Zauber hinterlegt.</EmptyState> :
      <div className="spell-list">
        {sheet.spells.map((spell) => <details key={spell.id}>
          <summary><span><strong>{spell.name}</strong>
            <small>{spell.level === 0 ? "Zaubertrick" : `Grad ${spell.level}`}{spell.school && ` · ${spell.school}`}</small></span>
            <ChevronDown size={18} /></summary>
          <div className="spell-content">
            <StatRows entries={[
              ["Wirkzeit", spell.castingTime ?? "–"], ["Reichweite", spell.range ?? "–"], ["Dauer", spell.duration ?? "–"],
            ]} />
            {spell.description && <p>{spell.description}</p>}
          </div>
        </details>)}
      </div>}
  </section>;
}

function CharacterHistory({ sheet }: { sheet: Sheet }) {
  const history = [
    ...sheet.hpHistory.map((entry) => ({ ...entry, summary: `${entry.previous} → ${entry.current} TP`, condition: null })),
    ...sheet.play.history,
  ].sort((a, b) => b.revision - a.revision).slice(0, 30);
  return <section className="panel"><h2 className="section-title">Charakterverlauf</h2>
    {history.length === 0 ? <EmptyState>Hier erscheinen gespeicherte Charakteraktionen.</EmptyState> :
      <ul className="item-list">{history.map((event) => <li key={event.revision}>
        <span><strong>{event.actor}</strong><small>{formatDate.format(new Date(event.createdAt))}</small></span>
        <span className="history-summary">{event.summary}{event.condition && ` · ${conditionNames[event.condition]}`}</span>
      </li>)}</ul>}
  </section>;
}

export function CharacterPage({ campaignId, id, session }: { campaignId: string; id: string; session: SignedIn }) {
  const campaignPath = `/campaigns/${campaignId}`;
  const path = `${campaignPath}/characters/${id}`;
  const { data: sheet, setData, reload, error } = useResource<Sheet>(path);
  const [tab, setTab] = useState(0);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [actionError, setActionError] = useState("");
  const draftOperation = useRef<{ key: string; id: string } | null>(null);

  function showHealth(hp: Health) {
    setData((current) => current && { ...current, hp });
    reload();
  }

  async function run(action: string, payload: object) {
    if (!sheet || busy) return false;
    const key = JSON.stringify([action, payload, sheet.hp.revision]);
    if (draftOperation.current?.key !== key) draftOperation.current = { key, id: crypto.randomUUID() };
    setBusy(true);
    setStatus("");
    setActionError("");
    try {
      const result = await api<{ revision: number; summary: string }>(`${path}/actions`, {
        method: "POST", csrf: session.csrfToken,
        body: { action, payload, expectedRevision: sheet.hp.revision, operationId: draftOperation.current.id },
      });
      draftOperation.current = null;
      setStatus(result.summary);
      setData(await api<Sheet>(path));
      return true;
    } catch (failure) {
      if (failure instanceof ApiError && failure.code === "revision_conflict") {
        draftOperation.current = null;
        reload();
      }
      setActionError(errorMessage(failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  const panels: ReactNode[] = sheet ? [
    <Overview sheet={sheet} />, <Inventory sheet={sheet} path={path} run={run} busy={busy} />,
    <Spells sheet={sheet} run={run} busy={busy} />,
    sheet.canEditHp ? <Actions sheet={sheet} run={run} busy={busy} /> :
      <EmptyState>Charakteraktionen stehen der Spielleitung und freigegebenen Mitspielenden zur Verfügung.</EmptyState>,
    <CharacterHistory sheet={sheet} />,
  ] : [];
  return <main className="workspace">
    <div className="heading-columns sheet-navigation">
      <BackLink to={campaignPath}>{sheet?.campaign.name ?? "Zur Kampagne"}</BackLink>
      {sheet && <Link className="button secondary" to={`${campaignPath}/maps`}><Map size={17} /> Battle Maps</Link>}
    </div>
    {error && <Alert>{error}</Alert>}
    {!sheet ? (!error && <Loading />) : <>
      <header className="sheet-heading">
        <div className="sheet-description">
          <span className="sheet-emblem" aria-hidden="true"><Shield size={38} strokeWidth={1.25} /></span>
          <div>
            <p className="eyebrow">{sheet.kind === "npc" ? "NSC-Bogen" : "Charakterbogen"}</p>
            <h1>{sheet.name}</h1>
            <p>{[sheet.species, sheet.className, sheet.level && `Stufe ${sheet.level}`].filter(Boolean).join(" · ")}</p>
            {sheet.background && <p className="source-note">{sheet.background}</p>}
          </div>
        </div>
        <HealthPanel sheet={sheet} csrf={session.csrfToken} path={path} onUpdate={showHealth} />
      </header>
      <nav className="sheet-tabs" aria-label="Abschnitte des Charakterbogens">
        {sections.map(({ label, icon: Icon }, index) => <button key={label} type="button" aria-pressed={tab === index}
          onClick={() => setTab(index)}><Icon size={18} />{label}</button>)}
      </nav>
      {actionError && <Alert>{actionError}</Alert>}
      {status && <p className="notice" role="status">{status}</p>}
      <div className="sheet-body">{panels[tab]}</div>
    </>}
  </main>;
}
