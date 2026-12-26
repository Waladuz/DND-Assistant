import { AlertCircle, ArrowLeft, Dice5, LoaderCircle } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { api, errorMessage, type Role } from "./api";

export const roleNames: Record<Role, string> = {
  DM: "Spielleitung",
  PLAYER: "Mitspielend",
  SPECTATOR: "Gast",
};

export const formatDate = new Intl.DateTimeFormat("de-DE", { dateStyle: "medium", timeStyle: "short" });

export function Brand({ link = false }: { link?: boolean }) {
  const mark = <><span className="brand-mark"><Dice5 size={22} strokeWidth={1.6} /></span><span>DND <strong>Assistant</strong></span></>;
  return link ? <Link className="brand" to="/">{mark}</Link> : <div className="brand">{mark}</div>;
}

export function Alert({ children }: { children: ReactNode }) {
  return <div className="alert" role="alert"><AlertCircle size={18} /><span>{children}</span></div>;
}

export function Loading() {
  return <div className="loading" role="status"><LoaderCircle size={19} /> Wird geladen …</div>;
}

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return <Link className="back-link" to={to}><ArrowLeft size={17} />{children}</Link>;
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <p className="empty-state">{children}</p>;
}

export function useResource<T>(path: string, merge?: (current: T | undefined, incoming: T) => T) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    api<T>(path, { signal: controller.signal }).then((result) => {
      if (!controller.signal.aborted) {
        setData((current) => merge ? merge(current, result) : result);
        setError("");
      }
    }).catch((failure) => {
      if (!controller.signal.aborted) setError(errorMessage(failure));
    });
    return () => controller.abort();
  }, [path, version, merge]);
  return { data, setData, error, reload: () => setVersion((previous) => previous + 1) };
}
