import { useState } from "react";
import { Link } from "react-router";
import { type BattleMapView } from "./api";
import { EmptyState } from "./ui";

export function MapInitiativePanel({ scene, campaignId, run, busy }: {
  scene: BattleMapView; campaignId: string; busy: boolean;
  run: (action: string, payload: object, revision?: number) => Promise<boolean>;
}) {
  const [confirmFinish, setConfirmFinish] = useState(false);
  const initiative = scene.initiative;
  const dm = scene.role === "DM";
  if (!initiative && !dm) return null;

  const draft = initiative?.status === "draft";
  const active = initiative?.status === "active";
  const participants = initiative?.participants ?? [];
  const currentParticipant = participants.find((entry) => entry.id === initiative?.currentTurn);
  const assigned = new Set(participants.flatMap((entry) => entry.tokenIds));
  const hasNewTokens = scene.tokens.some((token) => token.active && !assigned.has(token.id));
  const status = active ? `Runde ${initiative?.round}` : draft ? "Vorbereitung" : initiative ? "Beendet" : null;

  function combat(action: string) {
    if (initiative) void run(action, { encounterId: initiative.id }, initiative.revision);
  }

  return <section className="panel form-stack" aria-labelledby="map-initiative-heading">
    <header className="map-initiative-row">
      <h2 className="section-title" id="map-initiative-heading">Initiative</h2>
      {status && <span className="source-note">{status}</span>}
    </header>
    {dm && (!initiative || initiative.status === "finished") &&
      <button type="button" className="button secondary" disabled={busy || !scene.tokens.some((token) => token.active)}
        onClick={() => void run("prepare_combat", {})}>Kampf vorbereiten</button>}
    {dm && initiative && draft && <>
      <div className="map-initiative-actions">
        <button type="button" className="button primary" disabled={busy || (participants.length === 0 && !hasNewTokens)}
          onClick={() => combat("start_combat")}>Kampf starten</button>
        {hasNewTokens && <button type="button" className="button secondary" disabled={busy}
          onClick={() => void run("prepare_combat", {})}>Tokens übernehmen</button>}
      </div>
      <small className="source-note">Beim Start werden fehlende Initiativen gewürfelt.</small>
    </>}
    {dm && active && <div className="map-initiative-actions">
      <button type="button" className="button primary" disabled={busy} onClick={() => combat("advance_combat")}>Nächster Zug</button>
      {confirmFinish ? <button type="button" className="button secondary" disabled={busy}
        onClick={() => combat("finish_combat")}>Ende bestätigen</button> :
        <button type="button" className="button secondary" disabled={busy}
          onClick={() => setConfirmFinish(true)}>Kampf beenden</button>}
    </div>}
    {active && <p className="source-note" role="status">{currentParticipant ?
      `${currentParticipant.name} ist am Zug` : "Verdeckter Zug"}</p>}
    {initiative && participants.length === 0 &&
      <EmptyState>{dm ? "Keine Beteiligten in der Begegnung." : "Keine sichtbaren Beteiligten."}</EmptyState>}
    {participants.length > 0 && <ol className="map-initiative-list" aria-label="Initiativereihenfolge">
      {participants.map((participant) => {
        const current = initiative?.currentTurn === participant.id;
        return <li key={participant.id} aria-current={current ? "true" : undefined}>
          <div className="map-initiative-row">
            <div><strong>{participant.name}</strong>{!participant.active && <small>Deaktiviert</small>}</div>
            <span className="map-initiative-value">{participant.initiative ?? "–"}</span>
          </div>
          {participant.canRoll && <div className="map-initiative-actions">
            <button type="button" className="button secondary" disabled={busy}
              onClick={() => void run("roll_initiative", { participantId: participant.id, roll: null })}>Initiative würfeln</button>
            <form className="inline-form" onSubmit={(event) => {
              event.preventDefault();
              const roll = Number(new FormData(event.currentTarget).get("roll"));
              void run("roll_initiative", { participantId: participant.id, roll });
            }}>
              <label>Eigenes W20-Ergebnis<input name="roll" type="number" inputMode="numeric" min={1} max={20} required /></label>
              <button className="button secondary" disabled={busy}>Übernehmen</button>
            </form>
          </div>}
        </li>;
      })}
    </ol>}
    {dm && initiative && <Link className="text-button" to={`/campaigns/${campaignId}/encounters/${initiative.id}`}>
      Begegnung öffnen
    </Link>}
  </section>;
}
