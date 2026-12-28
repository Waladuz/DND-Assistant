import { ArrowRight, Dices, Plus, Swords } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router";
import { api, ApiError, errorMessage, type DashboardData, type EncounterView, type LibraryEntry, type SignedIn } from "./api";
import { encounterStatuses } from "./Dm";
import { Alert, BackLink, EmptyState, Loading, useResource } from "./ui";

type RunCommand = (action: string, payload: object) => Promise<boolean>;

function Setup({ base, run, busy }: { base: string; run: RunCommand; busy: boolean }) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("character");
  const [subject, setSubject] = useState("");
  const { data: dashboard, error } = useResource<DashboardData>(`${base}/dm`);
  const { data: monsters, error: monsterError } = useResource<LibraryEntry[]>(`${base}/dm/library/monsters?q=${encodeURIComponent(query)}`);
  const records = kind === "character" ? dashboard?.characters.filter(({ active }) => active) : monsters;

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const quantity = kind === "monster" ? Number(new FormData(event.currentTarget).get("quantity")) : 1;
    void run("add", { kind, subjectId: subject, quantity });
  }

  return <section className="panel encounter-setup">
    <h2 className="section-title"><Plus size={18} /> Beteiligte hinzufügen</h2>
    <label>Typ<select value={kind} onChange={(event) => { setKind(event.target.value); setSubject(""); }}>
      <option value="character">Charakter oder NSC</option><option value="monster">Monster</option>
    </select></label>
    {kind === "monster" && <form className="inline-form" onSubmit={(event) => {
      event.preventDefault();
      setSubject("");
      setQuery(String(new FormData(event.currentTarget).get("query")).trim());
    }}>
      <label>Monstersuche<input name="query" type="search" maxLength={120} /></label>
      <button className="button secondary">Suchen</button>
    </form>}
    {error || monsterError ? <Alert>{error || monsterError}</Alert> : records ? <form className="inline-form" onSubmit={add}>
      <label>{kind === "character" ? "Charakter" : "Monster"}<select name="subject" value={subject}
        onChange={(event) => setSubject(event.target.value)} required>
        <option value="">Auswählen</option>
        {records.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      {kind === "monster" && <label className="quantity">Anzahl<input name="quantity" type="number" defaultValue={1}
        min={1} max={12} required /></label>}
      <button className="button primary" disabled={!subject || busy}>Hinzufügen</button>
    </form> : <Loading />}
  </section>;
}

function Participants({ encounter, base, run, busy }: { encounter: EncounterView; base: string; run: RunCommand; busy: boolean }) {
  if (!encounter.participants.length) return <EmptyState>Füge Charaktere oder Monster zur Begegnung hinzu.</EmptyState>;

  function updateNumber(event: FormEvent<HTMLFormElement>, participantId: string, field: "value" | "current") {
    event.preventDefault();
    const value = Number(new FormData(event.currentTarget).get(field));
    void run(field === "value" ? "initiative" : "monster_hp", { participantId, [field]: value });
  }

  return <ul className="encounter-roster">
    {encounter.participants.map((participant) => {
      const current = encounter.currentTurn === participant.id;
      return <li key={participant.id} aria-current={current ? "true" : undefined}>
        <div className="participant-title">
          <strong>{participant.characterId ? <Link to={`${base}/characters/${participant.characterId}`}>{participant.name}</Link> :
            participant.name}</strong>
          {!participant.active && <span className="state-pill">Deaktiviert</span>}
          {current && <span className="state-pill active">Am Zug</span>}
        </div>
        <div className="participant-values">
          <span>Initiative <strong>{participant.initiative ?? "–"}</strong></span>
          <span>TP <strong>{participant.hpCurrent}/{participant.hpMax}</strong></span>
          {participant.monster && <span>RK <strong>{participant.monster.armorClass}</strong></span>}
        </div>
        {encounter.status === "draft" && participant.initiative === null && participant.bonus === null &&
          <p className="source-note">Initiative manuell setzen. Der Bonus fehlt.</p>}
        {encounter.status === "draft" && <form className="inline-form"
          onSubmit={(event) => updateNumber(event, participant.id, "value")}>
          <label>Initiative für {participant.name}<input key={participant.initiative ?? ""} name="value" type="number"
            defaultValue={participant.initiative ?? ""} min={-1000} max={1000} required /></label>
          <button className="button secondary" disabled={busy}>Setzen</button>
          <button className="text-button" type="button" disabled={busy} onClick={() =>
            void run("remove", { participantId: participant.id })}>Aus Entwurf entfernen</button>
        </form>}
        {encounter.status === "active" && participant.kind === "monster" && <form className="inline-form"
          onSubmit={(event) => updateNumber(event, participant.id, "current")}>
          <label>TP für {participant.name}<input key={participant.hpCurrent} name="current" type="number"
            defaultValue={participant.hpCurrent} min={0} max={participant.hpMax} required /></label>
          <button className="button secondary" disabled={busy}>TP speichern</button>
        </form>}
        {participant.monster?.actions.length ? <details className="encounter-actions"><summary>Monsteraktionen</summary>
          <ul>{participant.monster.actions.map((action, index) => <li key={index}><strong>{action.name}</strong>
            {action.description && <p>{action.description}</p>}</li>)}</ul>
        </details> : null}
      </li>;
    })}
  </ul>;
}

export function EncounterPage({ campaignId, id, session }: { campaignId: string; id: string; session: SignedIn }) {
  const base = `/campaigns/${campaignId}`;
  const path = `${base}/encounters/${id}`;
  const { data, error, reload, setData } = useResource<EncounterView>(path);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [confirmFinish, setConfirmFinish] = useState(false);
  const retry = useRef<{ key: string; id: string } | undefined>(undefined);

  async function run(action: string, payload: object) {
    if (!data || busy) return false;
    const key = JSON.stringify([action, payload, data.revision]);
    if (retry.current?.key !== key) retry.current = { key, id: crypto.randomUUID() };
    setBusy(true);
    setFailure("");
    try {
      const result = await api<EncounterView>(`${path}/commands`, {
        method: "POST", csrf: session.csrfToken,
        body: { operationId: retry.current.id, expectedRevision: data.revision, action, payload },
      });
      setData(result);
      retry.current = undefined;
      return true;
    } catch (problem) {
      setFailure(errorMessage(problem));
      if (problem instanceof ApiError && problem.code === "revision_conflict") reload();
      return false;
    } finally { setBusy(false); }
  }

  const ready = !!data?.participants.length && data.participants.every((entry) => entry.active && entry.initiative !== null);
  return <main className="workspace">
    <BackLink to={`${base}/dm`}>DM-Dashboard</BackLink>
    {error ? <Alert>{error}</Alert> : !data ? <Loading /> : <>
      <header className="page-heading heading-columns">
        <div><p className="eyebrow">{encounterStatuses[data.status]}</p><h1>{data.name}</h1></div>
        <button className="button secondary" type="button" disabled={busy} onClick={reload}>Aktualisieren</button>
      </header>
      {failure && <Alert>{failure}</Alert>}
      <div className={data.status === "draft" ? "encounter-grid" : ""}>
        {data.status === "draft" && <Setup base={base} run={run} busy={busy} />}
        <section className="panel">
          <header className="heading-columns">
            <h2 className="section-title"><Swords size={19} /> Initiative</h2>
            {data.status === "active" && <strong role="status">Runde {data.round}</strong>}
          </header>
          {data.status === "draft" && <>
            <form className="inline-form" onSubmit={(event: FormEvent<HTMLFormElement>) => {
              event.preventDefault();
              void run("rename", { name: new FormData(event.currentTarget).get("name") });
            }}>
              <label>Begegnungsname<input key={data.name} name="name" defaultValue={data.name} maxLength={120} required /></label>
              <button className="button secondary" disabled={busy}>Name speichern</button>
            </form>
            <div className="form-actions encounter-controls">
              <button className="button secondary" type="button" disabled={busy ||
                !data.participants.some(({ initiative, bonus }) => initiative === null && bonus !== null)}
                onClick={() => void run("roll_missing", {})}><Dices size={17} /> Fehlende Initiative würfeln</button>
              <button className="button primary" type="button" disabled={busy || !ready}
                onClick={() => void run("start", {})}>Begegnung starten</button>
            </div>
          </>}
          {data.status === "active" && <div className="form-actions encounter-controls">
            <button type="button" className="button primary" disabled={busy} onClick={() => void run("advance", {})}>
              Nächster Zug <ArrowRight size={17} />
            </button>
            {confirmFinish ? <button type="button" className="button secondary" disabled={busy}
              onClick={() => void run("finish", {})}>Ende bestätigen</button> : <button type="button" className="button secondary"
              onClick={() => setConfirmFinish(true)}>Begegnung beenden</button>}
          </div>}
          <Participants encounter={data} base={base} run={run} busy={busy} />
        </section>
      </div>
    </>}
  </main>;
}
