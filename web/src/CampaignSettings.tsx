import { useState, type FormEvent } from "react";
import {
  api, ApiError, errorMessage, type DashboardData, type RulesetChangePreview, type RulesetVersion, type SignedIn,
} from "./api";
import { Alert, Loading, useResource } from "./ui";

type Settings = DashboardData["campaign"];

export function CampaignSettings({ path, campaign, session, updated, refresh }: {
  path: string; campaign: Settings; session: SignedIn; updated: (campaign: Settings) => void; refresh: () => void;
}) {
  const { data: rulesets, error: rulesetError } = useResource<RulesetVersion[]>("/rulesets");
  const [selected, setSelected] = useState<string>();
  const [share, setShare] = useState<boolean>();
  const [preview, setPreview] = useState<RulesetChangePreview>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const target = selected ?? campaign.ruleset;
  const shared = share ?? campaign.catalogShared;
  const currentPreview = preview?.expectedRevision === campaign.revision ? preview : undefined;

  async function perform(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try { await action(); }
    catch (problem) {
      setError(errorMessage(problem));
      if (problem instanceof ApiError && problem.code === "revision_conflict") {
        setPreview(undefined);
        refresh();
      }
    } finally { setBusy(false); }
  }

  function checkRuleset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPreview(undefined);
    void perform(async () => setPreview(await api<RulesetChangePreview>(`${path}/ruleset/preview`, {
      method: "POST", csrf: session.csrfToken, body: { rulesetCode: target, expectedRevision: campaign.revision },
    })));
  }

  function switchRuleset() {
    if (!currentPreview) return;
    void perform(async () => {
      const result = await api<Settings>(`${path}/ruleset`, {
        method: "PUT", csrf: session.csrfToken, body: { rulesetCode: currentPreview.targetCode,
          expectedRevision: currentPreview.expectedRevision, characterRevisions: currentPreview.characterRevisions },
      });
      setPreview(undefined);
      setSelected(undefined);
      updated(result);
      setNotice(`Regelversion aktiv · ${result.rulesetLabel}`);
    });
  }

  function saveSharing(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void perform(async () => {
      const result = await api<Settings>(`${path}/catalog-share`, {
        method: "PUT", csrf: session.csrfToken, body: { shared, expectedRevision: campaign.revision },
      });
      setShare(undefined);
      updated(result);
      setNotice(result.catalogShared ? "Zauber- und Gegenstandskatalog freigegeben." : "Katalogfreigabe aufgehoben.");
    });
  }

  return <>
    <section className="panel form-stack">
      <h2 className="section-title">Regelversion</h2>
      {rulesetError ? <Alert>{rulesetError}</Alert> : !rulesets ? <Loading /> : <form className="inline-form" onSubmit={checkRuleset}>
        <label>Regelversion<select value={target} disabled={busy} onChange={(event) => {
          setSelected(event.target.value);
          setPreview(undefined);
        }}>
          {rulesets.map((ruleset) => <option value={ruleset.code} key={ruleset.code}>{ruleset.label}</option>)}
        </select></label>
        <button className="button secondary" disabled={busy || target === campaign.ruleset}>Wechsel prüfen</button>
      </form>}
      {currentPreview && <section className="form-stack" aria-label="Vorschau des Regelwechsels">
        <h3>{currentPreview.currentLabel} → {currentPreview.targetLabel}</h3>
        <p>Geprüfte Charaktere ({Object.keys(currentPreview.characterRevisions).length})</p>
        {currentPreview.effects.length > 0 && <ul className="item-list">
          {currentPreview.effects.map((effect) => <li key={effect.id}>
            <div className="form-stack">
              <strong>{effect.name}</strong>
              {effect.slots.length > 0 && <p>{effect.slots.map(({ level, previous, next }) =>
                `Zauberplätze Grad ${level} (${previous} → ${next})`).join(" · ")}</p>}
              {effect.notes.map((note) => <p key={note}>{note}</p>)}
            </div>
          </li>)}
        </ul>}
        <div className="form-actions"><button type="button" className="button primary" disabled={busy}
          onClick={switchRuleset}>Regelversion übernehmen</button></div>
      </section>}
    </section>
    {session.user.isAdmin && <section className="panel form-stack">
      <h2 className="section-title">Gemeinsamer Katalog</h2>
      <form className="form-stack" onSubmit={saveSharing}>
        <label className="checkbox"><input type="checkbox" checked={shared} disabled={busy}
          onChange={(event) => setShare(event.target.checked)} />Zauber und Gegenstände für alle Kampagnen freigeben</label>
        <div className="form-actions"><button className="button primary" disabled={busy || shared === campaign.catalogShared}>
          Katalogfreigabe speichern
        </button></div>
      </form>
    </section>}
    {error && <Alert>{error}</Alert>}
    {notice && <p role="status" className="notice">{notice}</p>}
  </>;
}
