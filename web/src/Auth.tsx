import { ArrowRight, KeyRound } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { api, errorMessage, type Role, type Session, type SignedIn } from "./api";
import { Alert, Brand, formatDate, Loading, roleNames } from "./ui";

function AuthLayout({ children }: { children: ReactNode }) {
  return <main className="auth-page">
    <div className="auth-main">
      <Brand link />
      <div className="auth-content">{children}</div>
    </div>
    <div className="auth-scene" aria-hidden="true" />
  </main>;
}

function LoginForm({ onLogin }: { onLogin: (session: SignedIn) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      onLogin(await api<SignedIn>("/session", {
        method: "POST", body: { username: form.get("username"), password: form.get("password") },
      }));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return <form className="form-stack" onSubmit={submit}>
    <label>Benutzername<input name="username" autoComplete="username" maxLength={32} required /></label>
    <label>Passwort<input name="password" type="password" autoComplete="current-password" maxLength={128} required /></label>
    {error && <Alert>{error}</Alert>}
    <button className="button primary wide" disabled={busy}>{busy ? "Anmeldung läuft …" : "Anmelden"}<ArrowRight size={18} /></button>
  </form>;
}

export function SignIn({ onLogin }: { onLogin: (session: SignedIn) => void }) {
  return <AuthLayout>
    <div className="auth-heading">
      <KeyRound size={23} strokeWidth={1.5} />
      <h1>Willkommen am Spieltisch</h1>
      <p>Öffne deine Kampagnen und Charakterbögen.</p>
    </div>
    <LoginForm onLogin={onLogin} />
    <p className="auth-note">Neue Konten werden über eine Einladung der Spielleitung angelegt.</p>
  </AuthLayout>;
}

interface Preview { campaignName: string; role: Role; expiresAt: string }

export function Join({ session, onLogin }: { session: Session; onLogin: (session: SignedIn) => void }) {
  const token = useLocation().hash.slice(1);
  const navigate = useNavigate();
  const [preview, setPreview] = useState<Preview>();
  const [login, setLogin] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    if (!/^[A-Za-z0-9_-]{43}$/.test(token)) {
      setError("Öffne den vollständigen Einladungslink deiner Spielleitung.");
      return;
    }
    setError("");
    setPreview(undefined);
    api<Preview>("/invitations/preview", { method: "POST", body: { token }, signal: controller.signal })
      .then(setPreview)
      .catch((failure) => { if (!controller.signal.aborted) setError(errorMessage(failure)); });
    return () => controller.abort();
  }, [token]);

  async function accept(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = session.user ? { token } : { token, ...Object.fromEntries(form) };
    setError("");
    setBusy(true);
    try {
      const result = await api<SignedIn & { campaignId: string }>("/invitations/accept", {
        method: "POST", body, csrf: session.user ? session.csrfToken : undefined,
      });
      onLogin(result);
      navigate(`/campaigns/${result.campaignId}`, { replace: true });
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return <AuthLayout>
    <div className="auth-heading">
      <KeyRound size={23} strokeWidth={1.5} />
      <h1>{preview ? preview.campaignName : "Kampagneneinladung"}</h1>
      {preview && <p>{roleNames[preview.role]} · Gültig bis {formatDate.format(new Date(preview.expiresAt))}</p>}
    </div>
    {error && <Alert>{error}</Alert>}
    {!preview && !error && <Loading />}
    {preview && (login && !session.user ? <LoginForm onLogin={onLogin} /> :
      <form className="form-stack" onSubmit={accept}>
        {session.user ? <p>Du trittst als <strong>{session.user.displayName}</strong> bei.</p> : <>
          <label>Anzeigename<input name="displayName" autoComplete="nickname" maxLength={80} required /></label>
          <label>Benutzername<input name="username" autoComplete="username" minLength={3} maxLength={32} required /></label>
          <label>Passwort<input name="password" type="password" autoComplete="new-password" minLength={12} maxLength={128}
            aria-describedby="password-hint" required /><small id="password-hint">Mindestens zwölf Zeichen.</small></label>
        </>}
        <button className="button primary wide" disabled={busy}>
          {busy ? "Einladung wird angenommen …" : "Einladung annehmen"}<ArrowRight size={18} />
        </button>
      </form>)}
    {preview && !session.user && <button className="text-button auth-note" onClick={() => setLogin(!login)}>
      {login ? "Neues Konto anlegen" : "Mit vorhandenem Konto anmelden"}
    </button>}
    {!preview && !!error && <Link className="text-button auth-note" to="/">Zum Spieltisch</Link>}
  </AuthLayout>;
}
