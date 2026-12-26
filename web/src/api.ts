export type Role = "DM" | "PLAYER" | "SPECTATOR";

export interface User {
  id: string;
  username: string;
  displayName: string;
  isAdmin: boolean;
}

export interface SignedIn {
  user: User;
  csrfToken: string;
}

export type Session = SignedIn | { user: null };

export interface Campaign {
  id: string;
  name: string;
  ruleset: string;
  role: Role;
}

export interface Health {
  current: number;
  maximum: number;
  revision: number;
}

export interface CharacterSummary {
  id: string;
  name: string;
  kind: "pc" | "npc";
  level: number | null;
  className: string | null;
  species: string | null;
  hp: Health;
}

export interface CampaignDetails {
  campaign: Campaign;
  characters: CharacterSummary[];
}

export interface CharacterSheet extends CharacterSummary {
  campaign: Campaign;
  canEditHp: boolean;
  abilities: Record<string, { score: number; modifier: number }>;
  savingThrows: Record<string, number>;
  skills: Record<string, number>;
  background: string | null;
  experience: number | null;
  baseAc: number | null;
  initiative: number | null;
  speed: number | null;
  items: { id: string; name: string; category: string; quantity: number; equipped: boolean }[];
  spells: {
    id: string; name: string; level: number; school: string | null; castingTime: string | null;
    range: string | null; duration: string | null; description: string | null;
  }[];
  slotOverride: number[] | null;
  hpHistory: { revision: number; previous: number; current: number; actor: string; createdAt: string }[];
  play: {
    tempHp: number;
    conditions: string[];
    slots: { level: number; maximum: number; remaining: number }[];
    hitDice: { sides: number; remaining: number } | null;
    requests: ItemRequest[];
    history: { revision: number; actor: string; createdAt: string; summary: string; condition: string | null }[];
  };
}

export interface ItemRequest {
  id: string;
  characterId: string;
  characterName: string;
  itemName: string;
  quantity: number;
  status: "pending" | "approved" | "denied";
}

export interface Invitation {
  id: string;
  role: Role;
  expiresAt: string;
  status: "pending" | "redeemed" | "expired" | "revoked";
}

export interface Management {
  members: { id: string; displayName: string; username: string; role: Role }[];
  characters: { id: string; name: string }[];
  grants: { characterId: string; userId: string }[];
  invitations: Invitation[];
  itemRequests: ItemRequest[];
}

export interface EncounterSummary {
  id: string;
  name: string;
  status: "draft" | "active" | "finished";
  round: number;
  imported: boolean;
}

export interface DashboardData {
  campaign: Campaign & { revision: number };
  encounters: EncounterSummary[];
  characters: Pick<CharacterSummary, "id" | "kind" | "name" | "className" | "level">[];
}

export type LibraryKind = "monsters" | "items" | "spells";
export type LibraryEntry = { id: string; name: string };
export type MonsterAction = { name: string; description: string | null };
export type MonsterSnapshot = { armorClass: number; speed: number; actions: MonsterAction[] };

export interface EncounterView extends EncounterSummary {
  revision: number;
  currentTurn: string | null;
  participants: {
    id: string;
    name: string;
    initiative: number | null;
    bonus: number | null;
    characterId: string | null;
    kind: "character" | "monster";
    hpCurrent: number;
    hpMax: number;
    monster: MonsterSnapshot | null;
  }[];
}

export interface BattleMapSummary {
  id: string;
  name: string;
  published: boolean;
}

export interface BattleToken {
  id: string;
  name: string;
  x: number;
  y: number;
  revision: number;
  kind: "character" | "monster";
  portraitPath: string | null;
  canMove: boolean;
}

export interface BattleMapView extends BattleMapSummary {
  width: number;
  height: number;
  revision: number;
  role: Role;
  imagePath: string;
  grid: { cellWidth: number; cellHeight: number; originX: number; originY: number; visible: boolean; snap: boolean };
  tokens: BattleToken[];
}

export class ApiError extends Error {
  constructor(
    public code: string, message: string, public details?: { hp?: Health; retryAfter?: number },
  ) {
    super(message);
  }
}

interface ApiOptions {
  method?: string;
  body?: object;
  csrf?: string;
  signal?: AbortSignal;
}

export async function api<T>(path: string, { method = "GET", body, csrf, signal }: ApiOptions = {}): Promise<T> {
  const headers = new Headers({ Accept: "application/json" });
  const form = body instanceof FormData;
  if (body !== undefined && !form) headers.set("Content-Type", "application/json");
  if (csrf) headers.set("X-CSRF-Token", csrf);
  const response = await fetch(`/api/v1${path}`, {
    method, headers, body: form ? body : body === undefined ? undefined : JSON.stringify(body), signal, cache: "no-store",
  });
  if (response.status === 204) return undefined as T;
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("Der Server hat keine gültige Antwort gesendet.");
  }
  const result = await response.json();
  if (!response.ok) {
    if (result.error.code === "signed_out") window.dispatchEvent(new Event("vtt:signed-out"));
    throw new ApiError(result.error.code, result.error.message, result.error.details);
  }
  return result as T;
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Die Anfrage ist fehlgeschlagen. Bitte versuche es erneut.";
}
