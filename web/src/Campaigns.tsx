import { ArrowUpRight, ChevronRight, Clipboard, KeyRound, Map, Plus, RefreshCw, ScrollText, Settings2, Shield, Users } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import {
  api, errorMessage, type Campaign, type CampaignDetails, type Invitation, type Management, type SignedIn,
  type RulesetVersion,
} from "./api";
import { Alert, BackLink, EmptyState, formatDate, Loading, roleNames, useResource } from "./ui";

function CampaignSetup({ session }: { session: SignedIn }) {
  const { data: rulesets, error } = useResource<RulesetVersion[]>("/rulesets");
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const retry = useRef<{ name: string; rulesetCode: string; id: string } | undefined>(undefined);
  const navigate = useNavigate();

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name"));
    const rulesetCode = String(form.get("rulesetCode"));
    if (retry.current?.name !== name || retry.current.rulesetCode !== rulesetCode) {
      retry.current = { name, rulesetCode, id: crypto.randomUUID() };
    }
    setBusy(true);
    setFailure("");
    try {
      const result = await api<Campaign>("/campaigns", { method: "POST", body: retry.current, csrf: session.csrfToken });
      navigate(`/campaigns/${result.id}/dm`);
    } catch (problem) { setFailure(errorMessage(problem)); }
    finally { setBusy(false); }
  }

  if (error) return <Alert>{error}</Alert>;
  if (!rulesets) return <Loading />;
  return <>
    <form className="panel inline-form" onSubmit={(event) => void create(event)}>
      <label>Kampagnenname<input name="name" maxLength={100} required /></label>
      <label>Regelversion<select name="rulesetCode" defaultValue="srd-5.2.1" required>
        {rulesets.map((ruleset) => <option value={ruleset.code} key={ruleset.code}>{ruleset.label}</option>)}
      </select></label>
      <button className="button primary" disabled={busy}>Kampagne anlegen</button>
    </form>
    {failure && <Alert>{failure}</Alert>}
  </>;
}

export function CampaignList({ session }: { session: SignedIn }) {
  const { data, error } = useResource<Campaign[]>("/campaigns");
  const [creating, setCreating] = useState(false);
  return <main className="workspace">
    <header className="page-heading heading-columns"><h1>Deine Kampagnen</h1>
      {session.user.isAdmin && <button className="button primary" type="button" onClick={() => setCreating(!creating)}>Neue Kampagne</button>}
    </header>
    {creating && <CampaignSetup session={session} />}
    {error ? <Alert>{error}</Alert> : !data ? <Loading /> : data.length === 0 ?
      <EmptyState>Du gehörst noch keiner Kampagne an. Nutze einen Einladungslink deiner Spielleitung.</EmptyState> :
      <div className="campaign-grid">
        {data.map((campaign) => <Link className="campaign-card" key={campaign.id} to={`/campaigns/${campaign.id}`}>
          <div className="card-top"><span className="tile-symbol"><ScrollText size={23} strokeWidth={1.5} /></span>
            <ArrowUpRight size={20} /></div>
          <h2>{campaign.name}</h2><p>{roleNames[campaign.role]} · {campaign.rulesetLabel}</p>
        </Link>)}
      </div>}
  </main>;
}

export function CampaignHome({ id }: { id: string }) {
  const { data, error } = useResource<CampaignDetails>(`/campaigns/${id}`);
  const path = `/campaigns/${id}`;
  return <main className="workspace">
    <BackLink to="/">Deine Kampagnen</BackLink>
    {error ? <Alert>{error}</Alert> : !data ? <Loading /> : <>
      <header className="page-heading heading-columns">
        <div><p className="eyebrow">{roleNames[data.campaign.role]} · {data.campaign.rulesetLabel}</p><h1>{data.campaign.name}</h1></div>
        <div className="form-actions">
          <Link className="button secondary" to={`${path}/journal`}><ScrollText size={18} /> Journal</Link>
          <Link className="button secondary" to={`${path}/maps`}><Map size={18} /> Battle Maps</Link>
          {data.campaign.role === "DM" && <Link className="button primary" to={`${path}/dm`}>DM-Dashboard</Link>}
          {data.campaign.role === "DM" && <Link className="button secondary" to={`${path}/management`}>
            <Settings2 size={18} /> Kampagne verwalten
          </Link>}
        </div>
      </header>
      <section aria-labelledby="characters-heading">
        <header className="heading-columns">
          <h2 className="section-title" id="characters-heading"><Users size={20} /> Charaktere</h2>
          {data.campaign.role === "DM" && <Link className="button secondary" to={`${path}/dm?tab=group&new=character`}>
            <Plus size={17} /> Charakter anlegen
          </Link>}
        </header>
        {data.characters.length === 0 ? <EmptyState>{data.campaign.role === "DM"
          ? "Diese Kampagne enthält noch keine Charaktere."
          : "Die Spielleitung hat dir noch keinen Charakter freigegeben."}</EmptyState> :
          <ul className="character-list">
            {data.characters.map((character) => <li key={character.id}>
              <Link to={`${path}/characters/${character.id}`}>
                <span className="tile-symbol" aria-hidden="true"><Shield size={22} strokeWidth={1.5} /></span>
                <span className="character-label"><strong>{character.name}</strong>
                  <small>{[character.kind === "npc" && "NSC", character.species, character.className, character.level && `Stufe ${character.level}`]
                    .filter(Boolean).join(" · ")}</small></span>
                <span className="list-hp">{character.hp.current}/{character.hp.maximum} TP</span><ChevronRight size={18} />
              </Link>
            </li>)}
          </ul>}
      </section>
    </>}
  </main>;
}

const invitationStatuses = {
  pending: "Offen", redeemed: "Angenommen", expired: "Abgelaufen", revoked: "Widerrufen",
};

export function CampaignManagement({ id, session }: { id: string; session: SignedIn }) {
  const path = `/campaigns/${id}`;
  const { data, setData, error } = useResource<Management>(`${path}/management`);
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [link, setLink] = useState<{ id: string; url: string }>();
  const [busy, setBusy] = useState(false);

  async function perform(action: () => Promise<void>) {
    setBusy(true);
    setActionError("");
    setNotice("");
    try { await action(); }
    catch (failure) { setActionError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const role = new FormData(event.currentTarget).get("role");
    void perform(async () => {
      const { token, ...invitation } = await api<Invitation & { token: string }>(`${path}/invitations`, {
        method: "POST", body: { role }, csrf: session.csrfToken,
      });
      setLink({ id: invitation.id, url: new URL(`/join#${token}`, window.location.origin).href });
      setData((current) => current && { ...current, invitations: [invitation, ...current.invitations] });
    });
  }

  function revoke(invitationId: string) {
    void perform(async () => {
      await api(`${path}/invitations/${invitationId}`, { method: "DELETE", csrf: session.csrfToken });
      setData((current) => current && {
        ...current,
        invitations: current.invitations.map((invite) =>
          invite.id === invitationId ? { ...invite, status: "revoked" } : invite),
      });
      setLink((current) => current?.id === invitationId ? undefined : current);
      setNotice("Einladung widerrufen.");
    });
  }

  function share(characterId: string, userId: string, allowed: boolean) {
    void perform(async () => {
      await api(`${path}/characters/${characterId}/access/${userId}`, {
        method: "PUT", body: { allowed }, csrf: session.csrfToken,
      });
      setData((current) => {
        if (!current) return current;
        const grants = current.grants.filter((grant) => grant.characterId !== characterId || grant.userId !== userId);
        if (allowed) grants.push({ characterId, userId });
        return { ...current, grants };
      });
      setNotice(allowed ? "Charakter freigegeben." : "Freigabe entfernt.");
    });
  }

  function decide(characterId: string, requestId: string, approved: boolean) {
    void perform(async () => {
      await api(`${path}/characters/${characterId}/item-requests/${requestId}`, {
        method: "PUT", body: { approved }, csrf: session.csrfToken,
      });
      setData((current) => current && { ...current, itemRequests: current.itemRequests.filter(({ id }) => id !== requestId) });
      setNotice(approved ? "Gegenstand freigegeben." : "Anfrage abgelehnt.");
    });
  }

  async function copyInvitation() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link.url);
      setNotice("Einladungslink kopiert.");
    } catch {
      setNotice("Markiere den Link im Feld, um ihn zu kopieren.");
    }
  }

  return <main className="workspace">
    <BackLink to={path}>Zur Kampagne</BackLink>
    <header className="page-heading heading-columns">
      <h1>Kampagne verwalten</h1>
      {data && <button className="button secondary" type="button" disabled={busy}
        onClick={() => void perform(async () => setData(await api<Management>(`${path}/management`)))}>
        <RefreshCw size={17} /> Aktualisieren
      </button>}
    </header>
    {error ? <Alert>{error}</Alert> : !data ? <Loading /> : <>
      {actionError && <Alert>{actionError}</Alert>}
      {notice && <p className="notice" role="status">{notice}</p>}
      <div className="management-grid">
        <section className="panel" aria-labelledby="invite-heading">
          <h2 className="section-title" id="invite-heading"><KeyRound size={20} /> Einladungen</h2>
          <form onSubmit={invite} className="invite-form">
            <label>Rolle<select name="role"><option value="PLAYER">Mitspielend</option><option value="SPECTATOR">Gast</option></select></label>
            <button className="button primary" disabled={busy}>Einladung erstellen</button>
          </form>
          {link && <div className="invite-link">
            <label>Einladungslink<input readOnly value={link.url} onFocus={(event) => event.target.select()} /></label>
            <button type="button" className="button secondary" onClick={copyInvitation}><Clipboard size={17} /> Kopieren</button>
          </div>}
          {data.invitations.length === 0 ? <EmptyState>Es gibt noch keine Einladungen.</EmptyState> :
            <ul className="invitation-list">
              {data.invitations.map((invitation) => <li key={invitation.id}>
                <div><strong>{roleNames[invitation.role]}</strong>
                  <small>{invitationStatuses[invitation.status]} · {formatDate.format(new Date(invitation.expiresAt))}</small></div>
                {invitation.status === "pending" && <button className="text-button" disabled={busy}
                  type="button" onClick={() => revoke(invitation.id)}>Widerrufen</button>}
              </li>)}
            </ul>}
        </section>
        <section className="panel" aria-labelledby="access-heading">
          <h2 className="section-title" id="access-heading"><Users size={20} /> Charakterfreigaben</h2>
          {!data.members.some(({ role }) => role !== "DM") && <EmptyState>Freigaben sind möglich, sobald jemand beigetreten ist.</EmptyState>}
          {data.members.filter(({ role }) => role !== "DM").map((member) => <fieldset className="member" key={member.id}>
            <legend>{member.displayName} <span>@{member.username} · {roleNames[member.role]}</span></legend>
            {data.characters.length === 0 && <p>Keine Charaktere verfügbar.</p>}
            {data.characters.map((character) => <label className="checkbox" key={character.id}>
              <input type="checkbox" checked={data.grants.some((grant) =>
                grant.userId === member.id && grant.characterId === character.id)}
                disabled={busy} onChange={(event) => share(character.id, member.id, event.target.checked)} />
              {character.name}
            </label>)}
          </fieldset>)}
        </section>
      </div>
      <section className="panel action-section-title" aria-labelledby="requests-heading">
        <h2 className="section-title" id="requests-heading">Offene Gegenstandsanfragen</h2>
        {data.itemRequests.length ? <ul className="invitation-list">
          {data.itemRequests.map((item) => <li key={item.id}>
            <div><strong>{item.quantity} × {item.itemName}</strong><small>{item.characterName}</small></div>
            <div className="form-actions">
              <button className="button primary" type="button" disabled={busy}
                onClick={() => decide(item.characterId, item.id, true)}>Freigeben</button>
              <button className="button secondary" type="button" disabled={busy}
                onClick={() => decide(item.characterId, item.id, false)}>Ablehnen</button>
            </div>
          </li>)}
        </ul> : <EmptyState>Es liegen keine offenen Anfragen vor.</EmptyState>}
      </section>
    </>}
  </main>;
}
