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
  rulesetLabel: string;
  role: Role;
  catalogShared: boolean;
}

export interface RulesetVersion {
  code: string;
  label: string;
}

export interface RulesetChangePreview {
  expectedRevision: number;
  characterRevisions: Record<string, number>;
  currentLabel: string;
  targetCode: string;
  targetLabel: string;
  effects: { id: string; name: string; notes: string[];
    slots: { level: number; previous: number; next: number }[] }[];
}

export interface Subclass {
  code: string;
  name: string;
  unlockLevel: number;
}

export interface CharacterFeature {
  id: string;
  source: "class" | "subclass";
  level: number;
  name: string;
  description: string;
}

interface LevelValues {
  level: number;
  hpMax: number;
  hpCurrent: number;
  proficiency: number;
  slots: number[];
}

export interface LevelUpPreview {
  expectedRevision: number;
  baseHp: number;
  constitutionModifier: number;
  hpGain: number;
  retroactiveHp: number;
  abilityChanges: { code: string; before: number; after: number }[];
  newFeatures: CharacterFeature[];
  progressionChanges: { name: string; before: string | null; after: string }[];
  slotsOverridden: boolean;
  before: LevelValues;
  after: LevelValues;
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
  active: boolean;
  level: number | null;
  className: string | null;
  species: string | null;
  hp: Health;
}

export interface CampaignDetails {
  campaign: Campaign;
  characters: CharacterSummary[];
}

export interface CharacterOptions {
  classOptions: { code: string; name: string; subclasses: Subclass[]; skills: string[]; skillLimit: number }[];
  coreSpecies: string[];
  additionalSpecies: string[];
  customClassForPlayer: boolean;
}

export interface CharacterSheet extends CharacterSummary {
  campaign: Campaign;
  canEditHp: boolean;
  proficiencyBonus: number | null;
  subclass: Subclass | null;
  features: CharacterFeature[];
  featureValues: Record<string, string>;
  advancement: {
    reason: string | null;
    nextLevel: number | null;
    hitDie: number | null;
    subclassOptions: (Subclass & { features: CharacterFeature[] })[];
    abilityImprovement: boolean;
    canApply: boolean;
    undoLevel: number | null;
  } | null;
  abilities: Record<string, { score: number; modifier: number }>;
  savingThrows: Record<string, number>;
  skills: Record<string, number>;
  editing: (CharacterOptions & {
    classCode: string;
    subclassCode: string | null;
    classSkills: string[];
    calculatedSkills: Record<string, number>;
    calculatedSaves: Record<string, number>;
    skillOverrides: Record<string, number>;
    saveOverrides: Record<string, number>;
    deletionBlocker: string | null;
  }) | null;
  background: string | null;
  experience: number | null;
  baseAc: number | null;
  initiative: number | null;
  speed: number | null;
  items: { id: string; itemId: string; name: string; category: string; quantity: number; equipped: boolean }[];
  spells: {
    id: string; name: string; level: number; school: string | null; castingTime: string | null;
    range: string | null; duration: string | null; description: string | null;
  }[];
  slotOverride: number[] | null;
  hpHistory: { revision: number; previous: number; current: number; actor: string; createdAt: string }[];
  play: {
    tempHp: number;
    shortRestMinimumHp: number;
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

export interface DashboardData extends CharacterOptions {
  campaign: Campaign & { revision: number };
  encounters: EncounterSummary[];
  characters: Pick<CharacterSummary, "id" | "kind" | "active" | "name" | "className" | "level">[];
}

export type LibraryKind = "monsters" | "items" | "spells";
export type LibraryEntry = { id: string; name: string; fromSharedCatalog?: boolean };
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
    active: boolean;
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
  active: boolean;
  portraitPath: string | null;
  canMove: boolean;
  defeated: boolean;
  characterId?: string | null;
  hp: { current: number; maximum: number; temporary: number } | null;
  attacks: AttackProfile[];
}

export type AttackKind = "weapon" | "spell" | "ability";

interface MapSavingThrow {
  ability: string;
  dc: number;
  halfOnSuccess: boolean;
}

export interface AttackProfile {
  id: string;
  name: string;
  kind: AttackKind;
  mode: "roll" | "save" | "manual" | "effect";
  attackBonus: number | null;
  damage: string | null;
  rangeCells: number | null;
  revision: number;
  available: boolean;
  canEnterRoll?: boolean;
  casting?: { level: number; slots: { level: number; maximum: number; remaining: number }[] };
  savingThrow?: MapSavingThrow;
  extraDicePerSlot?: number;
  tableNote?: string;
  setupHint?: string;
  editable?: boolean;
  itemId?: string | null;
  spellId?: string | null;
}

export interface MapAttackResult {
  attacker: string;
  target: string;
  profile: string;
  hitRoll: { die: number; bonus: number; total: number } | null;
  outcome: "miss" | "hit" | "critical" | "manual" | "saved" | "failed_save";
  damage: { expression: string; rolls: number[]; modifier: number; total: number; bonus?: number; beforeSave?: number } | null;
  savingThrow?: MapSavingThrow & { roll?: { die: number; bonus: number; total: number } };
  spellSlot?: { level: number; remaining: number };
  targetDefeated: boolean;
  armorClass?: number;
  hpLost?: number;
  tempHpLost?: number;
}

export interface MapInitiative {
  id: string;
  status: EncounterSummary["status"];
  revision: number;
  round: number;
  currentTurn: string | null;
  participants: {
    id: string;
    name: string;
    initiative: number | null;
    active: boolean;
    canRoll: boolean;
    tokenIds: string[];
  }[];
}

export interface BattleMapView extends BattleMapSummary {
  width: number;
  height: number;
  revision: number;
  role: Role;
  imagePath: string;
  fog: { enabled: boolean; revealRadius: number; overlayPath?: string | null };
  initiative: MapInitiative | null;
  grid: { cellWidth: number; cellHeight: number; originX: number; originY: number; visible: boolean; snap: boolean };
  tokens: BattleToken[];
  attack?: MapAttackResult;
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
