import { BookOpen, Lock } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { api, errorMessage, type Campaign, type SignedIn } from "./api";
import { Alert, BackLink, EmptyState, formatDate, Loading, useResource } from "./ui";

type Topic = {
  id: string; title: string; kind: "journal" | "session"; visibility: "dm" | "shared"; revision: number; updatedAt: string;
};
type TopicDetails = { topic: Topic; entries: { id: string; body: string; author: string | null; createdAt: string }[] };

function TopicView({ path, campaign, session, update }: {
  path: string; campaign: Campaign; session: SignedIn; update: (topic: Topic) => void;
}) {
  const { data, setData, error, reload } = useResource<TopicDetails>(path);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const retry = useRef<{ id: string; body: string } | undefined>(undefined);

  async function visibility() {
    if (!data) return;
    setBusy(true);
    setActionError("");
    try {
      const topic = await api<Topic>(`${path}/visibility`, { method: "PUT", csrf: session.csrfToken, body: {
        visibility: data.topic.visibility === "dm" ? "shared" : "dm", expectedRevision: data.topic.revision,
      } });
      setData({ ...data, topic });
      update(topic);
    } catch (failure) {
      setActionError(errorMessage(failure));
      reload();
    } finally { setBusy(false); }
  }

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = String(new FormData(form).get("body"));
    if (retry.current?.body !== body) retry.current = { body, id: crypto.randomUUID() };
    setBusy(true);
    setActionError("");
    try {
      await api(`${path}/entries`, { method: "POST", csrf: session.csrfToken, body: retry.current });
      const fresh = await api<TopicDetails>(path);
      setData(fresh);
      update(fresh.topic);
      form.reset();
      retry.current = undefined;
    } catch (failure) { setActionError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  if (error) return <Alert>{error}</Alert>;
  if (!data) return <Loading />;
  const { topic, entries } = data;
  const dm = campaign.role === "DM";
  const canWrite = dm || (campaign.role === "PLAYER" && topic.kind === "journal");
  return <section className="panel">
    <header className="heading-columns">
      <div><h2 className="section-title">{topic.title}</h2><p className="source-note">
        {topic.visibility === "dm" ? "Nur Spielleitung" : "Für Kampagnenmitglieder sichtbar"}</p></div>
      {dm && <button className="button secondary" type="button" disabled={busy} onClick={() => void visibility()}>
        {topic.visibility === "dm" ? "Mit Kampagne teilen" : "Nur Spielleitung"}
      </button>}
    </header>
    {actionError && <Alert>{actionError}</Alert>}
    {entries.length ? <ul className="journal-entries">
      {entries.map((entry) => <li key={entry.id}>
        <small>{entry.author && `${entry.author} · `}{formatDate.format(new Date(entry.createdAt))}</small>
        <p>{entry.body}</p>
      </li>)}
    </ul> : <EmptyState>Dieses Thema hat noch keine Einträge.</EmptyState>}
    {canWrite && <form className="form-stack" onSubmit={(event) => void add(event)}>
      <label>Neuer Eintrag<textarea name="body" rows={4} maxLength={20000} required /></label>
      <button className="button primary" disabled={busy}>Eintrag hinzufügen</button>
    </form>}
  </section>;
}

export function JournalPage({ id, session }: { id: string; session: SignedIn }) {
  const path = `/campaigns/${id}/journal`;
  const { data, setData, error, reload } = useResource<{ campaign: Campaign; topics: Topic[] }>(path);
  const [selected, setSelected] = useState("");
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const retry = useRef<{ key: string; id: string } | undefined>(undefined);
  const [detailRevision, setDetailRevision] = useState(0);

  function update(topic: Topic) {
    setData((current) => current && { ...current, topics: [topic, ...current.topics.filter((item) => item.id !== topic.id)]
      .sort((left, right) => Date.parse(right.updatedAt) - Date.parse(left.updatedAt)) });
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    const key = JSON.stringify(body);
    if (retry.current?.key !== key) retry.current = { key, id: crypto.randomUUID() };
    setBusy(true);
    setActionError("");
    try {
      const topic = await api<Topic>(path, { method: "POST", csrf: session.csrfToken, body: { ...body, id: retry.current.id } });
      update(topic);
      setSelected(topic.id);
      setCreating(false);
      retry.current = undefined;
    } catch (failure) { setActionError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  const topic = data?.topics.find((item) => item.id === selected) ?? data?.topics[0];
  return <main className="workspace">
    <BackLink to={`/campaigns/${id}`}>{data?.campaign.name ?? "Zur Kampagne"}</BackLink>
    <header className="page-heading heading-columns">
      <h1>Journal</h1>
      <div className="form-actions">
        <button className="button secondary" type="button" onClick={() => {
          reload();
          setDetailRevision((revision) => revision + 1);
        }}>Aktualisieren</button>
        {data?.campaign.role === "DM" && <button className="button primary" type="button"
          onClick={() => setCreating(!creating)}>{creating ? "Schließen" : "Neues Thema"}</button>}
      </div>
    </header>
    {error ? <Alert>{error}</Alert> : !data ? <Loading /> : <>
      {creating && <form className="panel journal-create inline-form" onSubmit={(event) => void create(event)}>
        <label>Titel<input name="title" maxLength={200} required /></label>
        <label>Bereich<select name="kind"><option value="journal">Journal</option><option value="session">Sitzungsnotizen</option></select></label>
        <label>Sichtbarkeit<select name="visibility"><option value="dm">Nur Spielleitung</option><option value="shared">Kampagne</option></select></label>
        <button className="button primary" disabled={busy}>Thema anlegen</button>
        {actionError && <Alert>{actionError}</Alert>}
      </form>}
      <div className="journal-grid">
        <nav className="panel journal-topics" aria-label="Journalthemen">
          <h2 className="section-title"><BookOpen size={19} /> Themen</h2>
          {data.topics.length ? <ul>{data.topics.map((item) => <li key={item.id}>
            <button type="button" className="button secondary" aria-pressed={topic?.id === item.id} onClick={() => setSelected(item.id)}>
              <span>{item.title}<small>{item.kind === "journal" ? "Journal" : "Sitzungsnotizen"}</small></span>
              {item.visibility === "dm" && <Lock size={16} aria-label="Nur Spielleitung" />}
            </button>
          </li>)}</ul> : <EmptyState>Es gibt noch keine sichtbaren Themen.</EmptyState>}
        </nav>
        {topic && <TopicView key={`${topic.id}/${detailRevision}`} path={`${path}/${topic.id}`}
          campaign={data.campaign} session={session} update={update} />}
      </div>
    </>}
  </main>;
}
