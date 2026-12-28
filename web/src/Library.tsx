import { Plus } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { api, ApiError, errorMessage, type LibraryEntry, type LibraryKind, type MonsterAction, type SignedIn } from "./api";
import { Alert, EmptyState, Loading, useResource } from "./ui";

type LibraryRecord = LibraryEntry & {
  revision: number;
  category?: string;
  level?: number;
  school?: string | null;
  castingTime?: string | null;
  range?: string | null;
  duration?: string | null;
  description?: string | null;
  hpMax?: number;
  armorClass?: number;
  dexterity?: number | null;
  speed?: number;
  experience?: number;
  notes?: string | null;
  hpFormula?: string | null;
  actions?: MonsterAction[];
};

const libraryNames: Record<LibraryKind, string> = { monsters: "Monster", items: "Gegenstände", spells: "Zauber" };
const singular: Record<LibraryKind, string> = { monsters: "Monster", items: "Gegenstand", spells: "Zauber" };
const categories = { weapon: "Waffe", armor: "Rüstung", tool: "Werkzeug", replenishable: "Verbrauchsgut", other: "Sonstiges" };

function LibraryEditor({ data, kind, path, session, saved, reload }: {
  data?: LibraryRecord; kind: LibraryKind; path: string; session: SignedIn;
  saved: (item: LibraryRecord) => void; reload?: () => void;
}) {
  const [actions, setActions] = useState(() => (data?.actions ?? []).map((action) => ({
    ...action, key: crypto.randomUUID(),
  })));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState(false);
  const draft = useRef<{ key: string; id: string } | undefined>(undefined);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    let payload: object;
    if (kind === "monsters") {
      payload = { ...form, hpMax: Number(form.hpMax), armorClass: Number(form.armorClass),
        dexterity: form.dexterity === "" ? null : Number(form.dexterity), speed: Number(form.speed), experience: Number(form.experience),
        actions: actions.map(({ name, description }) => ({ name, description })) };
    } else {
      payload = kind === "spells" ? { ...form, level: Number(form.level) } : form;
    }
    const key = JSON.stringify(payload);
    if (draft.current?.key !== key) draft.current = { key, id: crypto.randomUUID() };
    setBusy(true);
    setError("");
    setConflict(false);
    try {
      const item = await api<LibraryRecord>(data ? `${path}/${data.id}` : path, {
        method: data ? "PUT" : "POST", csrf: session.csrfToken,
        body: data ? { ...payload, expectedRevision: data.revision } : { ...payload, id: draft.current.id },
      });
      saved(item);
    } catch (failure) {
      setError(errorMessage(failure));
      setConflict(failure instanceof ApiError && failure.code === "revision_conflict");
    } finally { setBusy(false); }
  }

  return <section className="panel">
    <h2 className="section-title">{data?.name ?? `${singular[kind]} anlegen`}</h2>
    <form className="dm-editor" onSubmit={(event) => void submit(event)}>
      <label>Name<input name="name" defaultValue={data?.name} maxLength={120} required /></label>
      {kind === "items" && <label>Kategorie<select name="category" defaultValue={data?.category ?? "other"}>
        {Object.entries(categories).map(([key, title]) => <option key={key} value={key}>{title}</option>)}
      </select></label>}
      {kind === "spells" && <>
        <div className="dm-form-grid">
          <label>Grad<input type="number" name="level" defaultValue={data?.level ?? 0} min={0} max={9} required /></label>
          <label>Schule<input name="school" defaultValue={data?.school ?? ""} maxLength={100} /></label>
          <label>Wirkzeit<input name="castingTime" defaultValue={data?.castingTime ?? ""} maxLength={120} /></label>
          <label>Reichweite<input name="range" defaultValue={data?.range ?? ""} maxLength={120} /></label>
          <label>Dauer<input name="duration" defaultValue={data?.duration ?? ""} maxLength={120} /></label>
        </div>
        <label>Beschreibung<textarea name="description" rows={6} defaultValue={data?.description ?? ""} maxLength={20000} /></label>
      </>}
      {kind === "monsters" && <>
        <div className="dm-form-grid">
          <label>Maximale TP<input type="number" name="hpMax" min={1} max={9999} defaultValue={data?.hpMax ?? 10} required /></label>
          <label>Rüstungsklasse<input type="number" name="armorClass" min={0} max={100} defaultValue={data?.armorClass ?? 10} required /></label>
          <label>Geschicklichkeit<input type="number" name="dexterity" min={1} max={40}
            defaultValue={data ? data.dexterity ?? "" : 10} placeholder="Unbekannt" /></label>
          <label>Bewegungsrate<input type="number" name="speed" min={0} max={9999} defaultValue={data?.speed ?? 30} required /></label>
          <label>Erfahrung<input type="number" name="experience" min={0} max={2147483647} defaultValue={data?.experience ?? 0} required /></label>
        </div>
        {data?.hpFormula && <p className="source-note">Trefferwürfel aus Legacy: {data.hpFormula}</p>}
        <label>Notizen<textarea name="notes" rows={4} defaultValue={data?.notes ?? ""} maxLength={20000} /></label>
        <div>
          <h3>Monsteraktionen</h3>
          {actions.map((action, index) => <fieldset className="dm-editor monster-action" key={action.key}>
            <legend>Aktion {index + 1}</legend>
            <label>Aktionsname<input value={action.name} maxLength={200} required onChange={(event) =>
              setActions((rows) => rows.map((row) => row.key === action.key ? { ...row, name: event.target.value } : row))} /></label>
            <label>Aktionsbeschreibung<textarea rows={3} value={action.description ?? ""} maxLength={20000} onChange={(event) =>
              setActions((rows) => rows.map((row) => row.key === action.key ? { ...row, description: event.target.value } : row))} /></label>
            <button type="button" className="text-button" onClick={() => setActions((rows) => rows.filter((row) => row.key !== action.key))}>Aktion entfernen</button>
          </fieldset>)}
          <button type="button" className="button secondary" disabled={actions.length >= 30} onClick={() =>
            setActions((rows) => [...rows, { key: crypto.randomUUID(), name: "", description: null }])}>Aktion hinzufügen</button>
        </div>
      </>}
      {error && <Alert>{error}</Alert>}
      <div className="form-actions">
        <button className="button primary" disabled={busy}>{singular[kind]} speichern</button>
        {conflict && reload && <button className="button secondary" type="button" onClick={reload}>Aktuellen Stand laden</button>}
      </div>
    </form>
  </section>;
}

function SelectedRecord({ path, id, kind, session, saved }: {
  path: string; id: string; kind: LibraryKind; session: SignedIn; saved: (item: LibraryRecord) => void;
}) {
  const { data, error, reload, setData } = useResource<LibraryRecord>(`${path}/${id}`);
  if (error) return <Alert>{error}</Alert>;
  if (!data) return <Loading />;
  if (data.fromSharedCatalog) return <section className="panel form-stack">
    <h2 className="section-title">{data.name}</h2>
    <p className="source-note">Gemeinsamer Katalog</p>
    {kind === "items" && data.category && <p>{categories[data.category as keyof typeof categories]}</p>}
    {kind === "spells" && <>
      <dl className="stat-rows">
        <div><dt>Grad</dt><dd>{data.level}</dd></div>
        <div><dt>Schule</dt><dd>{data.school ?? "–"}</dd></div>
        <div><dt>Wirkzeit</dt><dd>{data.castingTime ?? "–"}</dd></div>
        <div><dt>Reichweite</dt><dd>{data.range ?? "–"}</dd></div>
        <div><dt>Dauer</dt><dd>{data.duration ?? "–"}</dd></div>
      </dl>
      {data.description && <p className="spell-content">{data.description}</p>}
    </>}
  </section>;
  return <LibraryEditor key={data.revision} data={data} path={path} kind={kind} session={session}
    reload={reload} saved={(item) => { setData(item); saved(item); }} />;
}

export function DmLibrary({ path, kind, session }: { path: string; kind: LibraryKind; session: SignedIn }) {
  const url = `${path}/${kind}`;
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string>();
  const [notice, setNotice] = useState("");
  const { data, error, reload } = useResource<LibraryEntry[]>(`${url}?q=${encodeURIComponent(query)}`);

  function saved(item: LibraryRecord) {
    setSelected(item.id);
    setNotice(`${singular[kind]} gespeichert.`);
    reload();
  }

  return <div className="library-grid">
    <aside className="panel">
      <header className="heading-columns">
        <h2 className="section-title">{libraryNames[kind]}</h2>
        <button className="button primary" type="button" onClick={() => { setNotice(""); setSelected("new"); }}>
          <Plus size={17} /> {singular[kind]} anlegen
        </button>
      </header>
      <form className="inline-form" onSubmit={(event) => {
        event.preventDefault();
        setQuery(String(new FormData(event.currentTarget).get("query")).trim());
      }}>
        <label>Suche<input name="query" type="search" maxLength={120} /></label>
        <button className="button secondary">Suchen</button>
      </form>
      {error ? <Alert>{error}</Alert> : !data ? <Loading /> : data.length ? <>
        <p className="library-count">{data.length} {data.length === 1 ? "Eintrag" : "Einträge"}</p>
        <div className="library-results" role="region" aria-label={`${libraryNames[kind]} – Ergebnisse`} tabIndex={0} key={query}>
          <ul className="dm-list">
            {data.map((item) => <li key={item.id}>
              <button type="button" className="button secondary" aria-pressed={selected === item.id}
                onClick={() => { setNotice(""); setSelected(item.id); }}>
                {item.name}{item.fromSharedCatalog && <small className="source-note">Gemeinsam</small>}
              </button>
            </li>)}
          </ul>
        </div>
      </> : <EmptyState>Keine Einträge gefunden.</EmptyState>}
    </aside>
    <div>
      {notice && <p className="notice" role="status">{notice}</p>}
      {selected === "new" ? <LibraryEditor kind={kind} path={url} session={session} saved={saved} /> : selected &&
        <SelectedRecord key={selected} id={selected} kind={kind} path={url} session={session} saved={saved} />}
    </div>
  </div>;
}
