import { LogOut } from "lucide-react";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useParams } from "react-router";
import "@fontsource-variable/inter";
import "@fontsource-variable/cormorant-garamond";
import "./style.css";
import { api, errorMessage, type Session, type SignedIn } from "./api";
import { Join, SignIn } from "./Auth";
import { CampaignHome, CampaignList, CampaignManagement } from "./Campaigns";
import { CharacterPage } from "./Character";
import { JournalPage } from "./Journal";
import { DmDashboard } from "./Dm";
import { EncounterPage } from "./Encounter";
import { BattleMapList, BattleMapPage } from "./BattleMaps";
import { Alert, Brand, Loading } from "./ui";

function CampaignRoute({ session, page }: {
  session: SignedIn; page: "home" | "manage" | "character" | "journal" | "dm" | "encounter" | "maps" | "map";
}) {
  const { campaignId, characterId, encounterId, mapId } = useParams();
  if (!campaignId) return <Navigate to="/" replace />;
  if (page === "manage") return <CampaignManagement key={campaignId} id={campaignId} session={session} />;
  if (page === "journal") return <JournalPage key={campaignId} id={campaignId} session={session} />;
  if (page === "dm") return <DmDashboard key={campaignId} id={campaignId} session={session} />;
  if (page === "maps") return <BattleMapList key={campaignId} campaignId={campaignId} session={session} />;
  if (page === "map" && mapId) return <BattleMapPage key={mapId} campaignId={campaignId} id={mapId} session={session} />;
  if (page === "encounter" && encounterId) {
    return <EncounterPage key={encounterId} campaignId={campaignId} id={encounterId} session={session} />;
  }
  if (page === "character" && characterId) {
    return <CharacterPage key={`${campaignId}/${characterId}`} campaignId={campaignId} id={characterId} session={session} />;
  }
  return <CampaignHome key={campaignId} id={campaignId} />;
}

function Workspace({ session, onLogout }: { session: SignedIn; onLogout: () => void }) {
  const [logoutBusy, setLogoutBusy] = useState(false);
  const [logoutError, setLogoutError] = useState("");

  async function signOut() {
    setLogoutBusy(true);
    setLogoutError("");
    try {
      await api("/session/logout", { method: "POST", csrf: session.csrfToken });
      onLogout();
    } catch (failure) {
      setLogoutError(errorMessage(failure));
    } finally {
      setLogoutBusy(false);
    }
  }

  return <>
    <a className="skip-link" href="#content">Zum Inhalt</a>
    <header className="topbar"><div className="topbar-inner">
      <Brand link />
      <div className="account">
        <span className="account-name">{session.user.displayName}</span>
        <button className="button secondary logout" type="button" disabled={logoutBusy} onClick={signOut}>
          <LogOut size={17} /> <span>Abmelden</span>
        </button>
      </div>
    </div></header>
    <div id="content">
      {logoutError && <div className="workspace"><Alert>{logoutError}</Alert></div>}
      <Routes>
        <Route index element={<CampaignList session={session} />} />
        <Route path="campaigns/:campaignId" element={<CampaignRoute session={session} page="home" />} />
        <Route path="campaigns/:campaignId/management" element={<CampaignRoute session={session} page="manage" />} />
        <Route path="campaigns/:campaignId/journal" element={<CampaignRoute session={session} page="journal" />} />
        <Route path="campaigns/:campaignId/dm" element={<CampaignRoute session={session} page="dm" />} />
        <Route path="campaigns/:campaignId/maps" element={<CampaignRoute session={session} page="maps" />} />
        <Route path="campaigns/:campaignId/maps/:mapId" element={<CampaignRoute session={session} page="map" />} />
        <Route path="campaigns/:campaignId/encounters/:encounterId" element={<CampaignRoute session={session} page="encounter" />} />
        <Route path="campaigns/:campaignId/characters/:characterId" element={<CampaignRoute session={session} page="character" />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  </>;
}

function App() {
  const [session, setSession] = useState<Session>();
  const [error, setError] = useState("");
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  useEffect(() => {
    const controller = new AbortController();
    api<Session>("/session", { signal: controller.signal }).then(setSession).catch((failure) => {
      if (!controller.signal.aborted) setError(errorMessage(failure));
    });
    const reset = () => setSession({ user: null });
    window.addEventListener("vtt:signed-out", reset);
    return () => {
      controller.abort();
      window.removeEventListener("vtt:signed-out", reset);
    };
  }, []);
  if (!session) return <main className="workspace">{error ? <Alert>{error}</Alert> : <Loading />}</main>;
  return <Routes>
    <Route path="/join" element={<Join session={session} onLogin={setSession} />} />
    <Route path="*" element={session.user ?
      <Workspace key={session.user.id} session={session} onLogout={() => setSession({ user: null })} /> :
      <SignIn onLogin={setSession} />} />
  </Routes>;
}

createRoot(document.getElementById("root")!).render(<BrowserRouter><App /></BrowserRouter>);
