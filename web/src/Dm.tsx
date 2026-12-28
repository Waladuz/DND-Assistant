import { BookOpen, ClipboardList, Map, Plus, Settings2, Shield, Swords, Users } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { CampaignSettings } from "./CampaignSettings";
import { CharacterOriginFields, readOrigin } from "./CharacterOrigin";
import { abilityNames } from "./CharacterStats";
import { api, errorMessage, type DashboardData, type EncounterSummary, type SignedIn } from "./api";
import { DmLibrary } from "./Library";
import { Alert, BackLink, EmptyState, Loading, useResource } from "./ui";

export const encounterStatuses = { draft: "Entwurf", active: "Läuft", finished: "Beendet" };

const tabs = [
  { key: "encounters", title: "Begegnungen", icon: Swords }, { key: "group", title: "Gruppe", icon: Users },
  { key: "monsters", title: "Monster", icon: Shield }, { key: "library", title: "Stammdaten", icon: ClipboardList },
  { key: "campaign", title: "Kampagne", icon: Settings2 },
];

function optionalNumber(form: FormData, key: string) {
  const value = form.get(key);
  return value ? Number(value) : null;
}

function EncounterList({ data, base, session }: { data: DashboardData; base: string; session: SignedIn }) {
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const retry = useRef<{ id: string; name: string } | undefined>(undefined);
  const navigate = useNavigate();

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name"));
    if (retry.current?.name !== name) retry.current = { id: crypto.randomUUID(), name };
    setBusy(true);
    setError("");
    try {
      const encounter = await api<EncounterSummary>(`${base}/encounters`, {
        method: "POST", body: retry.current, csrf: session.csrfToken,
      });
      navigate(`${base}/encounters/${encounter.id}`);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  return <section className="panel">
    <header className="heading-columns">
      <h2 className="section-title">Begegnungen</h2>
      <button className="button primary" type="button" onClick={() => setCreating(!creating)}>
        <Plus size={18} /> Neue Begegnung
      </button>
    </header>
    {creating && <form className="inline-form" onSubmit={(event) => void create(event)}>
      <label>Name der Begegnung<input name="name" maxLength={120} required /></label>
      <button className="button primary" disabled={busy}>Begegnung anlegen</button>
    </form>}
    {error && <Alert>{error}</Alert>}
    {data.encounters.length ? <ul className="dm-list">
      {data.encounters.map((entry) => <li key={entry.id}><Link to={`${base}/encounters/${entry.id}`}>
        <span><strong>{entry.name}</strong>{entry.imported && <small>Aus dem Legacy-Bestand</small>}</span>
        <span className={`state-pill ${entry.status}`}>{encounterStatuses[entry.status]}</span>
      </Link></li>)}
    </ul> : <EmptyState>Diese Kampagne hat noch keine Begegnungen.</EmptyState>}
  </section>;
}

function CharacterSetup({ data, base, session, creating, toggle }: {
  data: DashboardData; base: string; session: SignedIn; creating: boolean; toggle: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [kind, setKind] = useState("pc");
  const [level, setLevel] = useState("1");
  const retry = useRef<{ key: string; id: string } | undefined>(undefined);
  const navigate = useNavigate();

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload = {
      ...readOrigin(form), name: form.get("name"), kind: form.get("kind"),
      level: Number(form.get("level")), hpMax: Number(form.get("hpMax")), armorClass: Number(form.get("armorClass")),
      initiative: optionalNumber(form, "initiative"), speed: optionalNumber(form, "speed"), experience: optionalNumber(form, "experience"),
      abilities: Object.fromEntries(Object.keys(abilityNames).map((key) => [key, Number(form.get(key))])),
    };
    const key = JSON.stringify(payload);
    if (retry.current?.key !== key) retry.current = { key, id: crypto.randomUUID() };
    setBusy(true);
    setError("");
    try {
      const result = await api<{ id: string }>(`${base}/characters`, {
        method: "POST", body: { ...payload, id: retry.current.id }, csrf: session.csrfToken,
      });
      navigate(`${base}/characters/${result.id}`);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  return <section className="panel">
    <header className="heading-columns">
      <h2 className="section-title">Charaktere und NSCs</h2>
      <button className="button primary" type="button" onClick={toggle} aria-expanded={creating} disabled={busy}>
        {!creating && <Plus size={18} />}{creating ? "Anlage schließen" : "Charakter oder NSC anlegen"}
      </button>
    </header>
    {creating && <form className="dm-editor" onSubmit={(event) => void create(event)}>
      <div className="dm-form-grid">
        <label>Name<input name="name" maxLength={120} required /></label>
        <label>Typ<select name="kind" value={kind} onChange={(event) => setKind(event.target.value)}>
          <option value="pc">Spielercharakter</option><option value="npc">NSC</option>
        </select></label>
        <label>Stufe<input name="level" type="number" min={1} max={20} value={level} required
          onChange={(event) => setLevel(event.target.value)} /></label>
        <label>Maximale TP<input name="hpMax" type="number" min={1} max={9999} defaultValue={10} required /></label>
        <label>Rüstungsklasse<input name="armorClass" type="number" min={0} max={100} defaultValue={10} required /></label>
        <label>Initiative<input name="initiative" type="number" placeholder="Aus Geschicklichkeit" /></label>
        <label>Bewegungsrate<input name="speed" type="number" min={0} max={9999} /></label>
        <label>Erfahrungspunkte<input name="experience" type="number" min={0} max={2147483647} /></label>
      </div>
      <CharacterOriginFields options={data} kind={kind} level={Number(level)} />
      <fieldset><legend>Attribute</legend><div className="dm-form-grid">
        {Object.entries(abilityNames).map(([key, [label]]) => <label key={key}>{label}
          <input name={key} type="number" min={1} max={40} defaultValue={10} required />
        </label>)}
      </div></fieldset>
      <button className="button primary" disabled={busy}>Charakter anlegen</button>
    </form>}
    {error && <Alert>{error}</Alert>}
    {data.characters.length ? <ul className="dm-list">
      {data.characters.map((character) => <li key={character.id}>
        <Link to={`${base}/characters/${character.id}`}>
          <strong>{character.name}</strong><span>{character.kind === "npc" ? "NSC" : "Spielercharakter"}
            {!character.active && " · deaktiviert"}</span>
        </Link>
      </li>)}
    </ul> : <EmptyState>Diese Kampagne hat noch keine Charaktere.</EmptyState>}
  </section>;
}

export function DmDashboard({ id, session }: { id: string; session: SignedIn }) {
  const base = `/campaigns/${id}`;
  const { data, setData, error, reload } = useResource<DashboardData>(`${base}/dm`);
  const [query, setQuery] = useSearchParams();
  const tab = tabs.find((entry) => entry.key === query.get("tab"))?.key ?? "encounters";
  const creatingCharacter = query.get("new") === "character";
  const [catalog, setCatalog] = useState<"items" | "spells">("items");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [failure, setFailure] = useState("");

  async function rename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data) return;
    const name = new FormData(event.currentTarget).get("name");
    setSaving(true);
    setMessage("");
    setFailure("");
    try {
      const campaign = await api<DashboardData["campaign"]>(`${base}/dm`, {
        method: "PATCH", body: { name, expectedRevision: data.campaign.revision }, csrf: session.csrfToken,
      });
      setData({ ...data, campaign });
      setMessage("Kampagnenname gespeichert.");
    } catch (problem) { setFailure(errorMessage(problem)); }
    finally { setSaving(false); }
  }

  return <main className="workspace">
    <BackLink to={base}>{data?.campaign.name ?? "Zur Kampagne"}</BackLink>
    <header className="page-heading heading-columns">
      <div><h1>DM-Dashboard</h1>{data && <p className="source-note">{data.campaign.rulesetLabel}</p>}</div>
      <div className="form-actions"><Link className="button secondary" to={`${base}/management`}>
        <Users size={17} /> Kampagne verwalten
      </Link><Link className="button secondary" to={`${base}/journal`}><BookOpen size={17} /> Journal</Link>
        <Link className="button secondary" to={`${base}/maps`}><Map size={17} /> Battle Maps</Link></div>
    </header>
    {error ? <Alert>{error}</Alert> : !data ? <Loading /> : <>
      <nav className="sheet-tabs" aria-label="DM-Dashboard">
        {tabs.map(({ key, title, icon: Icon }) => <button key={key} type="button" aria-pressed={tab === key}
          onClick={() => { if (tab !== key) setQuery({ tab: key }, { replace: true }); }}><Icon size={17} />{title}</button>)}
      </nav>
      {tab === "encounters" && <EncounterList data={data} base={base} session={session} />}
      {tab === "group" && <CharacterSetup data={data} base={base} session={session} creating={creatingCharacter}
        toggle={() => setQuery(creatingCharacter ? { tab: "group" } : { tab: "group", new: "character" }, { replace: true })} />}
      {tab === "monsters" && <DmLibrary kind="monsters" path={`${base}/dm/library`} session={session} />}
      {tab === "library" && <>
        <div className="form-actions catalog-switch">
          <button type="button" className="button secondary" aria-pressed={catalog === "items"} onClick={() => setCatalog("items")}>Gegenstände</button>
          <button type="button" className="button secondary" aria-pressed={catalog === "spells"} onClick={() => setCatalog("spells")}>Zauber</button>
        </div>
        <DmLibrary key={catalog} kind={catalog} path={`${base}/dm/library`} session={session} />
      </>}
      {tab === "campaign" && <div className="form-stack"><section className="panel">
        <h2 className="section-title">Kampagnenname</h2>
        <form className="inline-form" onSubmit={(event) => void rename(event)}>
          <label>Name<input key={data.campaign.revision} name="name" defaultValue={data.campaign.name} maxLength={100} required /></label>
          <button className="button primary" disabled={saving}>Name speichern</button>
          <button className="button secondary" type="button" onClick={reload}>Aktuellen Stand laden</button>
        </form>
        {failure && <Alert>{failure}</Alert>}{message && <p role="status" className="notice">{message}</p>}
      </section>
        <CampaignSettings path={`${base}/dm`} campaign={data.campaign} session={session} refresh={reload}
          updated={(campaign) => { setData((current) => current && { ...current, campaign }); reload(); }} />
      </div>}
    </>}
  </main>;
}
