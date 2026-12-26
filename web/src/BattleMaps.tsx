import { ImagePlus, Map as MapIcon, Radio } from "lucide-react";
import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { io } from "socket.io-client";
import {
  api, ApiError, errorMessage, type BattleMapSummary, type BattleMapView, type BattleToken, type Campaign,
  type DashboardData, type LibraryEntry, type SignedIn,
} from "./api";
import { Alert, BackLink, EmptyState, Loading, useResource } from "./ui";

const MapCanvas = lazy(() => import("./MapCanvas"));

type MapList = {
  campaign: Campaign;
  maps: BattleMapSummary[];
  encounters: { id: string; name: string }[];
};

function newest(current: BattleMapView | undefined, incoming: BattleMapView) {
  return current && current.revision > incoming.revision ? current : incoming;
}

function settings(scene: BattleMapView) {
  return {
    name: scene.name, cellWidth: scene.grid.cellWidth, cellHeight: scene.grid.cellHeight, originX: scene.grid.originX,
    originY: scene.grid.originY, gridVisible: scene.grid.visible, snap: scene.grid.snap, published: scene.published,
  };
}

export function BattleMapList({ campaignId, session }: { campaignId: string; session: SignedIn }) {
  const base = `/campaigns/${campaignId}`;
  const path = `${base}/maps`;
  const { data, error, reload } = useResource<MapList>(path);
  const [creating, setCreating] = useState(false);
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const requestId = useRef<string | undefined>(undefined);
  const navigate = useNavigate();

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = new FormData(event.currentTarget);
    requestId.current ??= crypto.randomUUID();
    body.set("id", requestId.current);
    setBusy(true);
    setFailure("");
    try {
      const board = await api<BattleMapSummary>(path, { method: "POST", body, csrf: session.csrfToken });
      navigate(`${path}/${board.id}`);
    } catch (problem) {
      if (problem instanceof ApiError) requestId.current = undefined;
      setFailure(errorMessage(problem));
    } finally { setBusy(false); }
  }

  return <main className="workspace">
    <BackLink to={base}>{data?.campaign.name ?? "Zur Kampagne"}</BackLink>
    <header className="page-heading heading-columns">
      <h1>Battle Maps</h1>
      <div className="form-actions">
        <button className="button secondary" type="button" onClick={reload}>Aktualisieren</button>
        {data?.campaign.role === "DM" && <button className="button primary" type="button" onClick={() => setCreating(!creating)}>
          <ImagePlus size={18} /> Karte anlegen
        </button>}
      </div>
    </header>
    {error ? <Alert>{error}</Alert> : !data ? <Loading /> : <>
      {creating && <form className="panel map-upload" onSubmit={(event) => void upload(event)}
        onChange={() => { requestId.current = undefined; }}>
        <div className="dm-form-grid">
          <label>Kartenname<input name="name" maxLength={120} required /></label>
          <label>Kartenbild<input name="image" type="file" accept="image/png,image/jpeg,image/webp" required
            aria-describedby="map-upload-hint" /><small id="map-upload-hint">PNG, JPEG oder WebP bis 12 MB.</small></label>
          <label>Beteiligte aus Begegnung<select name="encounterId"><option value="">Ohne Begegnung</option>
            {data.encounters.map((entry) => <option value={entry.id} key={entry.id}>{entry.name}</option>)}
          </select></label>
        </div>
        {failure && <Alert>{failure}</Alert>}
        <div className="form-actions"><button className="button primary" disabled={busy}>Karte hochladen</button></div>
      </form>}
      {data.maps.length ? <ul className="dm-list">
        {data.maps.map((board) => <li key={board.id}><Link to={`${path}/${board.id}`}>
          <span className="map-list-label"><MapIcon size={20} /><strong>{board.name}</strong></span>
          {data.campaign.role === "DM" && <span className={`state-pill ${board.published ? "active" : "draft"}`}>
            {board.published ? "Freigegeben" : "Entwurf"}
          </span>}
        </Link></li>)}
      </ul> : <EmptyState>{data.campaign.role === "DM" ? "Lege eine Battle Map für die Kampagne an." :
        "Die Spielleitung hat noch keine Battle Map freigegeben."}</EmptyState>}
    </>}
  </main>;
}

type RunMapCommand = (action: string, payload: object, revision?: number) => Promise<boolean>;

function TokenPicker({ campaignId, run, busy }: { campaignId: string; run: RunMapCommand; busy: boolean }) {
  const base = `/campaigns/${campaignId}/dm`;
  const [kind, setKind] = useState("character");
  const [subject, setSubject] = useState("");
  const { data: dashboard, error } = useResource<DashboardData>(base);
  const { data: monsters, error: monsterError } = useResource<LibraryEntry[]>(`${base}/library/monsters`);
  const options = kind === "character" ? dashboard?.characters : monsters;

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (await run("add_token", { kind, subjectId: subject })) setSubject("");
  }

  return <section className="panel">
    <h2 className="section-title">Token hinzufügen</h2>
    {error || monsterError ? <Alert>{error || monsterError}</Alert> : !options ? <Loading /> :
      <form className="form-stack" onSubmit={(event) => void add(event)}>
        <label>Typ<select value={kind} onChange={(event) => { setKind(event.target.value); setSubject(""); }}>
          <option value="character">Charakter oder NSC</option><option value="monster">Monster</option>
        </select></label>
        <label>{kind === "character" ? "Charakter" : "Monster"}<select value={subject}
          onChange={(event) => setSubject(event.target.value)} required>
          <option value="">Auswählen</option>
          {options.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
        </select></label>
        <button className="button primary" disabled={busy || !subject}>Token platzieren</button>
      </form>}
  </section>;
}

function MapSettings({ scene, run, busy }: { scene: BattleMapView; run: RunMapCommand; busy: boolean }) {
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void run("settings", {
      name: data.get("name"), cellWidth: Number(data.get("cellWidth")), cellHeight: Number(data.get("cellHeight")),
      originX: Number(data.get("originX")), originY: Number(data.get("originY")), gridVisible: data.has("gridVisible"),
      snap: data.has("snap"), published: scene.published,
    });
  }

  return <details className="panel map-settings">
    <summary>Karteneinstellungen</summary>
    <form className="form-stack" onSubmit={save} key={JSON.stringify(settings(scene))}>
      <label>Kartenname<input name="name" defaultValue={scene.name} maxLength={120} required /></label>
      <div className="map-coordinate-grid">
        <label>Rasterbreite (px)<input name="cellWidth" defaultValue={scene.grid.cellWidth} type="number" min={4} max={512} required /></label>
        <label>Rasterhöhe (px)<input name="cellHeight" defaultValue={scene.grid.cellHeight} type="number" min={4} max={512} required /></label>
        <label>Rasterursprung X<input name="originX" defaultValue={scene.grid.originX} type="number" min={0} max={511} required /></label>
        <label>Rasterursprung Y<input name="originY" defaultValue={scene.grid.originY} type="number" min={0} max={511} required /></label>
      </div>
      <label className="checkbox"><input type="checkbox" name="gridVisible" defaultChecked={scene.grid.visible} /> Raster anzeigen</label>
      <label className="checkbox"><input type="checkbox" name="snap" defaultChecked={scene.grid.snap} /> Tokens am Raster ausrichten</label>
      <button className="button primary" disabled={busy}>Karte speichern</button>
    </form>
  </details>;
}

export function BattleMapPage({ campaignId, id, session }: { campaignId: string; id: string; session: SignedIn }) {
  const path = `/campaigns/${campaignId}/maps/${id}`;
  const { data: scene, error, reload, setData } = useResource<BattleMapView>(path, newest);
  const [connected, setConnected] = useState(false);
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const sending = useRef(false);
  const refetch = useRef(reload);
  const retry = useRef<{ key: string; id: string } | undefined>(undefined);
  refetch.current = reload;

  useEffect(() => {
    const stream = io("/maps", { transports: ["websocket"], auth: { campaignId, mapId: id, csrf: session.csrfToken } });
    const refresh = () => refetch.current();
    stream.on("connect", () => { setConnected(true); refresh(); });
    stream.on("disconnect", () => setConnected(false));
    stream.on("connect_error", () => setConnected(false));
    stream.on("map_changed", refresh);
    return () => { stream.disconnect(); };
  }, [campaignId, id, session.csrfToken]);

  async function updateMap(resource: string, method: "POST" | "PUT", body: object) {
    if (sending.current) return false;
    sending.current = true;
    setBusy(true);
    setFailure("");
    try {
      const fresh = await api<BattleMapView>(`${path}/${resource}`, {
        method, csrf: session.csrfToken, body,
      });
      setData((current) => newest(current, fresh));
      if (method === "POST") retry.current = undefined;
      return true;
    } catch (problem) {
      setFailure(errorMessage(problem));
      if (problem instanceof ApiError) {
        if (method === "POST") retry.current = undefined;
        reload();
      }
      return false;
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  async function run(action: string, payload: object, revision = scene?.revision ?? 0) {
    if (!scene || sending.current) return false;
    const key = JSON.stringify([action, payload, revision]);
    if (retry.current?.key !== key) retry.current = { key, id: crypto.randomUUID() };
    return updateMap("commands", "POST", { operationId: retry.current.id, expectedRevision: revision, action, payload });
  }

  function move(token: BattleToken, point: { x: number; y: number }) {
    return run("move", { tokenId: token.id, ...point }, token.revision);
  }

  async function uploadPortrait(event: FormEvent<HTMLFormElement>, token: BattleToken) {
    event.preventDefault();
    const form = event.currentTarget;
    if (await updateMap(`tokens/${token.id}/portrait`, "PUT", new FormData(form))) form.reset();
  }

  const tokens = scene?.tokens ?? [];
  const token = tokens.find((entry) => entry.id === selected);
  return <main className="workspace map-workspace">
    <BackLink to={`/campaigns/${campaignId}/maps`}>Battle Maps</BackLink>
    {error ? <Alert>{error}</Alert> : !scene ? <Loading /> : <>
      <header className="page-heading heading-columns">
        <div><p className="eyebrow">{scene.role === "DM" && !scene.published ? "Privater Entwurf" : "Battle Map"}</p><h1>{scene.name}</h1></div>
        <div className="form-actions">
          <span className={`map-connection ${connected ? "connected" : ""}`} role="status"><Radio size={16} />
            {connected ? "Live verbunden" : "Verbindung wird aufgebaut"}</span>
          {scene.role === "DM" && <button type="button" className="button primary" disabled={busy} onClick={() =>
            void run("settings", { ...settings(scene), published: !scene.published })}>
            {scene.published ? "Freigabe aufheben" : "Karte freigeben"}
          </button>}
        </div>
      </header>
      {failure && <Alert>{failure}</Alert>}
      <div className="map-layout">
        <Suspense fallback={<Loading />}><MapCanvas scene={scene} selected={selected} onMove={move} onSelect={setSelected} /></Suspense>
        <aside className="map-sidebar">
          <section className="panel">
            <h2 className="section-title">Tokens</h2>
            {tokens.length === 0 ? <EmptyState>Auf dieser Karte stehen noch keine Tokens.</EmptyState> :
              <label>Token auswählen<select value={token?.id ?? ""} onChange={(event) => setSelected(event.target.value)}>
                <option value="">Auswählen</option>
                {tokens.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
              </select></label>}
            {token?.canMove && <form className="form-stack map-token-form" key={`${token.id}/${token.revision}`} onSubmit={(event) => {
              event.preventDefault();
              const values = new FormData(event.currentTarget);
              void move(token, { x: Number(values.get("x")), y: Number(values.get("y")) });
            }}>
              <div className="map-coordinate-grid">
                <label>Position X<input name="x" type="number" min={0} max={scene.width - 1} defaultValue={token.x} required /></label>
                <label>Position Y<input name="y" type="number" min={0} max={scene.height - 1} defaultValue={token.y} required /></label>
              </div>
              <button className="button secondary" disabled={busy}>Token bewegen</button>
            </form>}
            {token && scene.role === "DM" && <>
              <form className="form-stack map-token-form" key={token.id} onSubmit={(event) => void uploadPortrait(event, token)}>
                <label>Tokenbild<input name="image" type="file" accept="image/png,image/jpeg,image/webp" required
                  aria-describedby="token-portrait-hint" /><small id="token-portrait-hint">PNG, JPEG oder WebP bis 12 MB. Das Bild gilt für diese Figur auf allen Karten.</small></label>
                <button className="button secondary" disabled={busy}>{token.portraitPath ? "Bild ersetzen" : "Bild speichern"}</button>
              </form>
              <button type="button" className="text-button" disabled={busy}
                onClick={() => void run("remove_token", { tokenId: token.id })}>Token entfernen</button>
            </>}
          </section>
          {scene.role === "DM" && <><TokenPicker campaignId={campaignId} run={run} busy={busy} />
            <MapSettings scene={scene} run={run} busy={busy} /></>}
        </aside>
      </div>
    </>}
  </main>;
}
