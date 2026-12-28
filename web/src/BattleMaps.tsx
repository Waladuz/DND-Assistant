import { Crosshair, ImagePlus, Map as MapIcon, Radio } from "lucide-react";
import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { io } from "socket.io-client";
import {
  api, ApiError, errorMessage, type AttackProfile, type BattleMapSummary, type BattleMapView, type BattleToken,
  type Campaign, type DashboardData, type LibraryEntry, type MapAttackResult, type SignedIn,
} from "./api";
import { AttackDialog, AttackProfiles, type AttackInput } from "./MapCombat";
import { type FogMode } from "./MapCanvas";
import { MapInitiativePanel } from "./MapInitiative";
import { Alert, BackLink, EmptyState, Loading, useResource } from "./ui";

const MapCanvas = lazy(() => import("./MapCanvas"));

type MapList = {
  campaign: Campaign;
  maps: BattleMapSummary[];
  encounters: { id: string; name: string }[];
};

function newest(current: BattleMapView | undefined, incoming: BattleMapView) {
  if (!current) return incoming;
  if (current.revision > incoming.revision) return current;
  if (current.revision === incoming.revision && current.initiative && incoming.initiative &&
      current.initiative.id === incoming.initiative.id && current.initiative.revision > incoming.initiative.revision) return current;
  return incoming;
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
type MapCommand = { operationId: string; expectedRevision: number; action: string; payload: object };

function TokenPicker({ campaignId, run, busy }: { campaignId: string; run: RunMapCommand; busy: boolean }) {
  const base = `/campaigns/${campaignId}/dm`;
  const [kind, setKind] = useState("character");
  const [subject, setSubject] = useState("");
  const { data: dashboard, error } = useResource<DashboardData>(base);
  const { data: monsters, error: monsterError } = useResource<LibraryEntry[]>(`${base}/library/monsters`);
  const options = kind === "character" ? dashboard?.characters.filter(({ active }) => active) : monsters;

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

function FogPanel({ fog, mode, onMode, run, busy }: {
  fog: BattleMapView["fog"]; mode: FogMode | null; onMode: (mode: FogMode | null) => void; run: RunMapCommand; busy: boolean;
}) {
  const { enabled, revealRadius } = fog;
  async function toggle() {
    if (await run("fog_settings", { enabled: !enabled })) onMode(null);
  }

  return <section className="panel form-stack" aria-labelledby="map-fog-heading">
    <header className="map-fog-heading">
      <h2 className="section-title" id="map-fog-heading">Fog of War</h2>
      <span className="source-note">{enabled ? "Nebel aktiv" : "Nebel aus"}</span>
    </header>
    <button type="button" className={`button ${enabled ? "secondary" : "primary"}`} disabled={busy}
      onClick={() => void toggle()}>{enabled ? "Nebel deaktivieren" : "Nebel aktivieren"}</button>
    <label>Sicht beim Bewegen
      <select value={revealRadius} disabled={busy} onChange={(event) => void run("fog_radius", { radius: Number(event.target.value) })}>
        <option value={0}>Manuell</option>
        <option value={1}>1 Feld Radius</option>
        {[2, 3, 4, 5, 6, 7, 8].map((radius) => <option key={radius} value={radius}>{radius} Felder Radius</option>)}
      </select>
    </label>
    {enabled && <>
      <div className="map-fog-actions">
        <button type="button" className="button secondary" aria-pressed={mode === "reveal"} disabled={busy}
          onClick={() => onMode("reveal")}>Aufdecken</button>
        <button type="button" className="button secondary" aria-pressed={mode === "cover"} disabled={busy}
          onClick={() => onMode("cover")}>Verhüllen</button>
        <button type="button" className="button secondary" aria-pressed={mode === null} disabled={busy}
          onClick={() => onMode(null)}>Tokens bewegen</button>
        <button type="button" className="text-button" disabled={busy} onClick={() => void run("fog_reset", {})}>
          Alles verhüllen
        </button>
      </div>
      <small className="source-note">{mode ? "Klicke ein Feld auf der Karte an oder ziehe einen Bereich auf." :
        "Getönte Flächen sind für Spieler verdeckt."}</small>
    </>}
  </section>;
}

export function BattleMapPage({ campaignId, id, session }: { campaignId: string; id: string; session: SignedIn }) {
  const path = `/campaigns/${campaignId}/maps/${id}`;
  const { data: scene, error, reload, setData } = useResource<BattleMapView>(path, newest);
  const [connected, setConnected] = useState(false);
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [fogMode, setFogMode] = useState<FogMode | null>(null);
  const [aim, setAim] = useState<{ attackerId: string; targetId?: string }>();
  const [attackResult, setAttackResult] = useState<MapAttackResult>();
  const [uncertainAttack, setUncertainAttack] = useState(false);
  const sending = useRef(false);
  const refetch = useRef(reload);
  const retry = useRef<{ key: string; command: MapCommand } | undefined>(undefined);
  const attackButton = useRef<HTMLButtonElement>(null);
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

  async function updateMap(resource: string, method: "POST" | "PUT", body: object, isAttack = false) {
    if (sending.current) return false;
    sending.current = true;
    setBusy(true);
    setFailure("");
    try {
      const { attack, ...fresh } = await api<BattleMapView>(`${path}/${resource}`, {
        method, csrf: session.csrfToken, body,
      });
      setData((current) => newest(current, fresh));
      if (method === "POST") retry.current = undefined;
      if (attack) setAttackResult(attack);
      if (isAttack) setUncertainAttack(false);
      return true;
    } catch (problem) {
      setFailure(errorMessage(problem));
      if (problem instanceof ApiError) {
        if (method === "POST") retry.current = undefined;
        if (isAttack) setUncertainAttack(false);
        reload();
      } else if (isAttack) {
        setUncertainAttack(true);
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
    if (retry.current?.key !== key) {
      retry.current = { key, command: { operationId: crypto.randomUUID(), expectedRevision: revision, action, payload } };
    }
    return updateMap("commands", "POST", retry.current.command, action === "attack");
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
  const attacker = tokens.find((entry) => entry.id === aim?.attackerId && entry.canMove);
  const target = tokens.find((entry) => entry.id === aim?.targetId);
  const attackTargets = (source: BattleToken) => tokens.filter((entry) => entry.id !== source.id && entry.active && !entry.defeated
    && (scene?.role === "DM" || entry.kind === "monster")
    && (!source.characterId || entry.characterId !== source.characterId));
  const targets = attacker && !target ? attackTargets(attacker) : undefined;
  const activeFogMode = scene?.role === "DM" && scene.fog.enabled && !attacker ? fogMode : null;

  function chooseToken(tokenId: string) {
    if (aim && attacker) {
      if (!sending.current && targets?.some((entry) => entry.id === tokenId)) {
        setAttackResult(undefined);
        setUncertainAttack(false);
        setFailure("");
        setAim({ attackerId: attacker.id, targetId: tokenId });
      }
    } else {
      setSelected(tokenId);
    }
  }

  function endAttack() {
    if (retry.current?.command.action === "attack") retry.current = undefined;
    setAim(undefined);
    setAttackResult(undefined);
    setUncertainAttack(false);
    setFailure("");
    requestAnimationFrame(() => attackButton.current?.focus());
  }

  function rollAttack(profile: AttackProfile, input: AttackInput) {
    if (!attacker || !target) return;
    void run("attack", {
      tokenId: attacker.id, targetId: target.id, profileId: profile.id, profileRevision: profile.revision, ...input,
    });
  }

  function retryAttack() {
    const command = retry.current?.command;
    if (command?.action === "attack") void updateMap("commands", "POST", command, true);
  }

  return <main className="workspace map-workspace">
    <BackLink to={`/campaigns/${campaignId}/maps`}>Battle Maps</BackLink>
    {error ? <Alert>{error}</Alert> : !scene ? <Loading /> : <>
      <header className="page-heading heading-columns">
        <div><p className="eyebrow">{scene.role === "DM" && !scene.published ? "Privater Entwurf" : "Battle Map"}</p><h1>{scene.name}</h1></div>
        <div className="form-actions">
          <span className={`map-connection ${connected ? "connected" : ""}`} role="status"><Radio size={16} />
            {connected ? "Live verbunden" : "Verbindung wird aufgebaut"}</span>
          {scene.role !== "DM" && <span className="map-connection">{scene.fog.enabled ? "Nebel aktiv" : "Nebel aus"}</span>}
          {scene.role === "DM" && <button type="button" className="button primary" disabled={busy} onClick={() =>
            void run("settings", { ...settings(scene), published: !scene.published })}>
            {scene.published ? "Freigabe aufheben" : "Karte freigeben"}
          </button>}
        </div>
      </header>
      {failure && !(attacker && target) && <Alert>{failure}</Alert>}
      <div className="map-layout">
        <Suspense fallback={<Loading />}><MapCanvas scene={scene} selected={selected} onMove={move} onSelect={chooseToken}
          targetIds={targets?.map((entry) => entry.id)} fogMode={activeFogMode}
          onEditFog={(area, revision) => void run("fog_area", area, revision)} /></Suspense>
        <aside className="map-sidebar">
          {scene.role === "DM" && <FogPanel fog={scene.fog} mode={activeFogMode}
            onMode={setFogMode} run={run} busy={busy || Boolean(attacker)} />}
          <MapInitiativePanel key={scene.initiative?.id ?? "none"} scene={scene} campaignId={campaignId} run={run} busy={busy} />
          <section className="panel">
            <h2 className="section-title">Tokens</h2>
            {tokens.length === 0 ? <EmptyState>{scene.fog.enabled && scene.role !== "DM" ?
              "Keine sichtbaren Tokens." : "Auf dieser Karte stehen noch keine Tokens."}</EmptyState> :
              <label>Token auswählen<select value={token?.id ?? ""} disabled={Boolean(attacker)}
                onChange={(event) => { setSelected(event.target.value); setAim(undefined); }}>
                <option value="">Auswählen</option>
                {tokens.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}{!entry.active && " · deaktiviert"}</option>)}
              </select></label>}
            {scene.role === "PLAYER" && scene.fog.enabled && scene.fog.revealRadius > 0 &&
              <p className="map-token-health">{tokens.some((entry) => entry.canMove) ?
                "Bewege deine Figur auf ein benachbartes Feld, um den Nebel aufzudecken." :
                "Zum Erkunden brauchst du hier einen Token für einen freigegebenen Charakter."}</p>}
            {token?.hp && <p className="map-token-health">{token.hp.current} / {token.hp.maximum} TP
              {token.hp.temporary > 0 && <> · {token.hp.temporary} temporäre TP</>}</p>}
            {token?.defeated && <p className="map-token-health">0 TP · außer Gefecht</p>}
            {attacker && targets ? <div className="map-aim form-stack">
              <p role="status">Wähle ein Ziel auf der Karte.</p>
              <label>Angriffsziel<select value="" onChange={(event) => chooseToken(event.target.value)}>
                <option value="">Ziel auswählen</option>
                {targets.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}
                  {tokens.filter((item) => item.name === entry.name).length > 1 ? ` (${entry.x}, ${entry.y})` : ""}</option>)}
              </select></label>
              <button type="button" className="button secondary" onClick={endAttack}>Zielwahl abbrechen</button>
            </div> : token?.canMove && !attacker && <div className="map-aim">
              <button type="button" ref={attackButton} className="button primary"
                disabled={busy || token.defeated || !token.attacks.some((entry) => entry.available) || !attackTargets(token).length}
                onClick={() => { setFailure(""); setAim({ attackerId: token.id }); }}><Crosshair size={18} /> Angriff starten</button>
              {!token.defeated && !token.attacks.some((entry) => entry.available) && <small>Für diese Figur ist kein Angriff verfügbar.</small>}
              {!token.defeated && !attackTargets(token).length && <small>Auf dieser Karte ist kein aktives Ziel verfügbar.</small>}
            </div>}
            {token?.canMove && <form className="form-stack map-token-form" key={`${token.id}/${token.revision}`} onSubmit={(event) => {
              event.preventDefault();
              if (attacker) return;
              const values = new FormData(event.currentTarget);
              void move(token, { x: Number(values.get("x")), y: Number(values.get("y")) });
            }}>
              <div className="map-coordinate-grid">
                <label>Position X<input name="x" type="number" min={0} max={scene.width - 1} defaultValue={token.x} disabled={Boolean(attacker)} required /></label>
                <label>Position Y<input name="y" type="number" min={0} max={scene.height - 1} defaultValue={token.y} disabled={Boolean(attacker)} required /></label>
              </div>
              <button className="button secondary" disabled={busy || Boolean(attacker)}>Token bewegen</button>
            </form>}
            {token && scene.role === "DM" && <>
              {token.kind === "monster" && token.hp && <form className="form-stack map-token-form"
                key={`${token.id}/hp/${token.hp.current}/${token.hp.maximum}`} onSubmit={(event) => {
                  event.preventDefault();
                  const current = Number(new FormData(event.currentTarget).get("current"));
                  void run("set_token_hp", { tokenId: token.id, current });
                }}>
                <label>Trefferpunkte<input type="number" name="current" min={0} max={token.hp.maximum} defaultValue={token.hp.current} required /></label>
                <button className="button secondary" disabled={busy}>TP speichern</button>
              </form>}
              <form className="form-stack map-token-form" key={token.id} onSubmit={(event) => void uploadPortrait(event, token)}>
                <label>Tokenbild<input name="image" type="file" accept="image/png,image/jpeg,image/webp" required
                  aria-describedby="token-portrait-hint" /><small id="token-portrait-hint">PNG, JPEG oder WebP bis 12 MB. Das Bild gilt für diese Figur auf allen Karten.</small></label>
                <button className="button secondary" disabled={busy}>{token.portraitPath ? "Bild ersetzen" : "Bild speichern"}</button>
              </form>
              <button type="button" className="text-button" disabled={busy}
                onClick={() => void run("remove_token", { tokenId: token.id })}>Token entfernen</button>
            </>}
          </section>
          {scene.role === "DM" && <>{token && <AttackProfiles key={token.id} token={token}
            campaignId={campaignId} run={run} busy={busy} />}
            <TokenPicker campaignId={campaignId} run={run} busy={busy} />
            <MapSettings scene={scene} run={run} busy={busy} /></>}
        </aside>
      </div>
      {attacker && target && <AttackDialog key={`${attacker.id}/${target.id}`} scene={scene} attacker={attacker} target={target}
        result={attackResult} failure={failure} busy={busy} onRoll={rollAttack} retry={uncertainAttack ? retryAttack : undefined}
        onClose={endAttack} />}
    </>}
  </main>;
}
