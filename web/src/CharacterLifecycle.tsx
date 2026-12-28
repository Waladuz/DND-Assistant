import { useState } from "react";
import { useNavigate } from "react-router";
import { api, errorMessage, type CharacterSheet } from "./api";
import { type RunAction } from "./Play";
import { Alert } from "./ui";

export function CharacterLifecycle({ sheet, run, path, csrf, refresh, busy }: {
  sheet: CharacterSheet; run: RunAction; path: string; csrf: string; refresh: () => void; busy: boolean;
}) {
  const [confirmRevision, setConfirmRevision] = useState<number>();
  const [deleting, setDeleting] = useState(false);
  const [failure, setFailure] = useState("");
  const navigate = useNavigate();
  const blocker = sheet.editing?.deletionBlocker;
  const confirm = confirmRevision !== undefined;

  async function remove() {
    if (confirmRevision === undefined || deleting || busy || blocker) return;
    setDeleting(true);
    setFailure("");
    try {
      await api(path, { method: "DELETE", csrf, body: { expectedRevision: confirmRevision } });
      navigate(`/campaigns/${sheet.campaign.id}/dm?tab=group`, { replace: true });
    } catch (problem) {
      setFailure(errorMessage(problem));
      setConfirmRevision(undefined);
      refresh();
    } finally { setDeleting(false); }
  }

  return <section className="panel" aria-labelledby="character-lifecycle-title">
    <h2 className="section-title" id="character-lifecycle-title">Figur verwalten</h2>
    <div className="form-actions">
      <button type="button" className="button secondary" disabled={busy || deleting || confirm}
        onClick={() => void run("set_active", { active: !sheet.active })}>
        {sheet.active ? "Deaktivieren" : "Reaktivieren"}
      </button>
      <button type="button" className="button secondary" disabled={busy || deleting || confirm || !!blocker}
        aria-describedby={blocker ? "character-delete-note" : undefined}
        onClick={() => { setConfirmRevision(sheet.hp.revision); setFailure(""); }}>
        Charakter löschen
      </button>
    </div>
    {blocker && <p className="source-note" id="character-delete-note">{blocker}</p>}
    {confirm && <div role="group" aria-label="Löschen bestätigen" className="form-stack">
      <p className="source-note">Die Figur {sheet.name}, ihr Bogen und ihre Charakterhistorie werden dauerhaft gelöscht.</p>
      <div className="form-actions">
        <button type="button" className="button primary" disabled={busy || deleting} onClick={() => void remove()}>
          Endgültig löschen
        </button>
        <button type="button" className="button secondary" disabled={deleting} onClick={() => setConfirmRevision(undefined)}>
          Löschen abbrechen
        </button>
      </div>
    </div>}
    {failure && <Alert>{failure}</Alert>}
  </section>;
}
