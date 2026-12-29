import { Crosshair, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { type AttackKind, type AttackProfile, type BattleMapView, type BattleToken, type CharacterSheet,
  type MapAttackResult } from "./api";
import { abilityNames } from "./CharacterStats";
import { Alert, Loading, useResource } from "./ui";

type RunMapCommand = (action: string, payload: object) => Promise<boolean>;

const kindNames: Record<AttackKind, string> = { weapon: "Waffe", spell: "Zauber", ability: "Fähigkeit" };
const outcomes = { critical: "Kritischer Treffer", hit: "Treffer", miss: "Fehlschlag", manual: "Schaden erfasst",
  saved: "Rettungswurf gelungen", failed_save: "Rettungswurf misslungen" };

export type AttackInput = {
  bonusDamage?: number; manualDamage?: number; manualRoll?: { attackBonus: number; damage: string };
  slotLevel?: number | null; saveBonus?: number;
};

function signed(value: number) {
  return value >= 0 ? `+${value}` : String(value);
}

function saveLabel(ability: string) {
  return abilityNames[ability as keyof typeof abilityNames]?.[0] ?? ability;
}

function reach(grid: BattleMapView["grid"], a: BattleToken, b: BattleToken) {
  return Math.max(
    Math.abs(Math.floor((a.x - grid.originX) / grid.cellWidth) - Math.floor((b.x - grid.originX) / grid.cellWidth)),
    Math.abs(Math.floor((a.y - grid.originY) / grid.cellHeight) - Math.floor((b.y - grid.originY) / grid.cellHeight)),
  );
}

function AttackReceipt({ result }: { result: MapAttackResult }) {
  const { hitRoll, damage, savingThrow, spellSlot } = result;
  return <section className="attack-receipt" role="status">
    <h3>{outcomes[result.outcome]}</h3>
    <p>{result.attacker} setzt {result.profile} gegen {result.target} ein.</p>
    <dl>
      {hitRoll && <div><dt>Trefferwurf</dt><dd>W20 {hitRoll.die} {signed(hitRoll.bonus)} = <strong>{hitRoll.total}</strong>
        {result.armorClass !== undefined && <> · RK {result.armorClass}</>}</dd></div>}
      {savingThrow && <div><dt>Rettungswurf</dt><dd>{saveLabel(savingThrow.ability)} · SG {savingThrow.dc}
        {savingThrow.roll && <> · W20 {savingThrow.roll.die} {signed(savingThrow.roll.bonus)} =
          {" "}<strong>{savingThrow.roll.total}</strong></>}</dd></div>}
      {damage && <>
        {damage.rolls.length > 0 && <div><dt>Schadenswurf</dt><dd>[{damage.rolls.join(", ")}] {signed(damage.modifier)}</dd></div>}
        {damage.bonus !== undefined && <div><dt>Zusatzschaden</dt><dd>{signed(damage.bonus)}</dd></div>}
        <div><dt>Schaden gesamt</dt><dd><strong>{damage.total}</strong>
          {damage.beforeSave !== undefined && <> · halbiert von {damage.beforeSave}</>}
          {result.hpLost !== undefined && <> · −{result.hpLost} TP
            {Boolean(result.tempHpLost) && <> · −{result.tempHpLost} temporäre TP</>}</>}</dd></div>
      </>}
      {spellSlot && <div><dt>Zauberplatz verbraucht</dt><dd>Grad {spellSlot.level} · {spellSlot.remaining} frei</dd></div>}
    </dl>
    {result.targetDefeated && <p>{result.target} hat 0 TP.</p>}
  </section>;
}

function AttackInputs({ profile, dm, busy }: { profile: AttackProfile; dm: boolean; busy: boolean }) {
  const [direct, setDirect] = useState(!profile.canEnterRoll);
  const casting = profile.casting;
  const availableSlots = casting?.slots.filter((entry) => entry.remaining > 0) ?? [];
  const firstSlot = availableSlots[0]?.level.toString() ?? "";
  const [pickedSlot, setPickedSlot] = useState(firstSlot);
  const selectedSlot = (dm && pickedSlot === "free") || availableSlots.some(({ level }) => String(level) === pickedSlot)
    ? pickedSlot : firstSlot;
  if (profile.mode === "effect") return <p>Werte den Effekt dieses Zaubers am Spieltisch aus.</p>;
  const manual = profile.mode === "manual";
  const save = profile.savingThrow;
  const needsSlot = casting !== undefined && casting.level > 0;
  const blocked = busy || (needsSlot && !selectedSlot);
  return <>
    {profile.tableNote && <p className="source-note">{profile.tableNote}</p>}
    {profile.setupHint && <p className="source-note">{profile.setupHint}</p>}
    {needsSlot && <>
      <label>Zauberplatz
        <select name="slotLevel" value={selectedSlot} disabled={busy || (!availableSlots.length && !dm)} required
          onChange={(event) => setPickedSlot(event.target.value)}>
          <option value="" disabled>Platz für Grad {casting.level} oder höher wählen</option>
          {casting.slots.map(({ level, remaining }) => <option key={level} value={level} disabled={remaining === 0}>
            Grad {level} · {remaining} frei
          </option>)}
          {dm && <option value="free">Ohne Zauberplatz</option>}
        </select>
      </label>
      {!dm && availableSlots.length === 0 && <small className="source-note">Keine passenden Zauberplätze verfügbar.</small>}
      {Boolean(profile.extraDicePerSlot) && <small className="source-note">
        Je Platzgrad über {casting.level} +{profile.extraDicePerSlot} Schadenswürfel.
      </small>}
    </>}
    {manual && profile.canEnterRoll && <label>Auswertung
      <select value={direct ? "direct" : "roll"} onChange={(event) => setDirect(event.target.value === "direct")} disabled={busy}>
        <option value="roll">Treffer und Schaden würfeln</option>
        <option value="direct">Schaden direkt anwenden</option>
      </select>
    </label>}
    {manual && direct ? <>
      <label>Manueller Schaden<input name="manualDamage" type="number" min={0} max={9999} required disabled={busy}
        aria-describedby="manual-damage-hint" /><small id="manual-damage-hint">Trage den am Spieltisch ermittelten Gesamtschaden ein.</small>
      </label>
      <button className="button primary" disabled={blocked}>Schaden anwenden</button>
    </> : <>
      {manual && <div className="map-coordinate-grid">
        <label>Angriffsbonus<input name="manualBonus" type="number" min={-99} max={99} defaultValue={profile.attackBonus ?? 0}
          required disabled={busy} /></label>
        <label>Schadenswürfel<input name="manualDice" placeholder="1d8+3" maxLength={16} required disabled={busy} /></label>
      </div>}
      {save && dm && <label>Rettungswurfbonus des Ziels (optional)
        <input name="saveBonus" type="number" min={-99} max={99} disabled={busy} />
        <small className="source-note">Ein Eintrag ersetzt den Bonus aus den Zielwerten.</small>
      </label>}
      <label>Zusatzschaden (optional)<input name="bonusDamage" type="number" min={0} max={9999} placeholder="0"
        disabled={busy} aria-describedby="bonus-damage-hint" /><small id="bonus-damage-hint">{save ?
          "Zählt zum Schadenswurf vor einer Halbierung." : "Fester Bonus bei einem Treffer."}</small></label>
      <button className="button primary" disabled={blocked}><Crosshair size={18} />
        {busy ? "Würfelt …" : save ? "Rettungswurf würfeln" : "Angriff würfeln"}
      </button>
    </>}
  </>;
}

export function AttackDialog({ scene, attacker, target, result, busy, failure, onRoll, retry, onClose }: {
  scene: BattleMapView; attacker: BattleToken; target: BattleToken; result?: MapAttackResult;
  busy: boolean; failure: string; onRoll: (profile: AttackProfile, input: AttackInput) => void;
  retry?: () => void; onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const distance = reach(scene.grid, attacker, target);
  const options = attacker.attacks.filter((attack) => attack.available);
  const inRange = (attack: AttackProfile) => attack.rangeCells === null || attack.rangeCells >= distance;
  function initialChoice(choices: AttackProfile[]) {
    return (choices.find((attack) => (attack.mode === "roll" || attack.mode === "save") && inRange(attack))
      ?? choices.find((attack) => attack.mode === "manual" && inRange(attack))
      ?? choices.find((attack) => attack.mode === "effect"))?.id ?? "";
  }
  const [picked, setPicked] = useState(() => initialChoice(options));
  const [filter, setFilter] = useState("");
  const choices = options.filter((attack) => !filter || attack.kind === filter);
  const action = choices.find((attack) => attack.id === picked && (attack.mode === "effect" || inRange(attack)));
  const ready = !result && !attacker.defeated && !target.defeated;

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ready || !action || action.mode === "effect" || busy) return;
    const form = new FormData(event.currentTarget);
    const input: AttackInput = {};
    const slot = form.get("slotLevel");
    if (slot) input.slotLevel = slot === "free" ? null : Number(slot);
    const saveBonus = form.get("saveBonus");
    if (typeof saveBonus === "string" && saveBonus !== "") input.saveBonus = Number(saveBonus);
    if (form.has("manualDamage")) {
      onRoll(action, { ...input, manualDamage: Number(form.get("manualDamage")) });
      return;
    }
    const bonusDamage = Number(form.get("bonusDamage"));
    if (bonusDamage) input.bonusDamage = bonusDamage;
    if (action.mode === "manual") {
      input.manualRoll = { attackBonus: Number(form.get("manualBonus")), damage: String(form.get("manualDice")) };
    }
    onRoll(action, input);
  }

  return <dialog ref={dialog} className="attack-dialog" aria-labelledby="attack-dialog-title" onCancel={(event) => {
    event.preventDefault();
    if (!busy) onClose();
  }}>
    <header>
      <div><h2 id="attack-dialog-title">Angriff auf {target.name}</h2><p>{attacker.name} · {distance} Rasterfeld{distance === 1 ? "" : "er"} Abstand</p></div>
      <button type="button" className="button secondary attack-close" aria-label="Angriffsfenster schließen"
        disabled={busy} onClick={onClose}><X size={20} /></button>
    </header>
    {failure && <Alert>{failure}</Alert>}
    {result ? <AttackReceipt result={result} /> : retry ?
      <button type="button" className="button primary" disabled={busy} onClick={retry}>Angriff erneut senden</button> :
      <form className="form-stack" onSubmit={submit}>
      {!ready ? <Alert>Eine der Figuren hat keine Trefferpunkte mehr.</Alert> : <>
        {options.length > 5 && <label>Angriffe anzeigen<select value={filter} disabled={busy} onChange={(event) => {
          const value = event.target.value;
          setFilter(value);
          setPicked(initialChoice(options.filter((attack) => !value || attack.kind === value)));
        }}>
          <option value="">Alle</option>
          {Object.entries({ weapon: "Waffen", spell: "Zauber", ability: "Fähigkeiten" })
            .filter(([kind]) => options.some((attack) => attack.kind === kind))
            .map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}
        </select></label>}
        <fieldset className="attack-choices">
          <legend>Angriff wählen</legend>
          <div className="attack-choice-list">{choices.map((profile) => <label className="attack-choice" key={profile.id}>
            <input type="radio" name="attackProfile" value={profile.id} checked={picked === profile.id}
              disabled={busy || (profile.mode !== "effect" && !inRange(profile))} onChange={() => setPicked(profile.id)} />
            <span><strong>{profile.name}</strong>
              <small>{kindNames[profile.kind]}
                {profile.casting && (profile.casting.level ? ` · Grad ${profile.casting.level}` : " · Zaubertrick")}
                {profile.mode === "roll" && profile.attackBonus !== null && <> · Angriff {signed(profile.attackBonus)} · Schaden {profile.damage}</>}
                {profile.savingThrow && <> · {saveLabel(profile.savingThrow.ability)}-Rettungswurf SG {profile.savingThrow.dc}
                  {" · "}{profile.damage} Schaden{profile.savingThrow.halfOnSuccess ? " · halber Schaden bei Erfolg" : " bei Fehlschlag"}</>}
                {profile.mode === "manual" && " · Manuelle Auswertung"}
                {profile.mode === "effect" && " · Effekt"}
                {profile.rangeCells !== null && <> · {profile.rangeCells} {profile.rangeCells === 1 ? "Feld" : "Felder"}</>}
              </small></span>
          </label>)}</div>
        </fieldset>
        {choices.length === 0 && <p>Für diese Figur ist derzeit kein Angriff verfügbar.</p>}
        {choices.length > 0 && choices.every((profile) => profile.mode !== "effect" && !inRange(profile)) &&
          <p>Das Ziel ist außer Reichweite. Schließe das Fenster, um den Token zu bewegen.</p>}
        {action && <AttackInputs key={action.id} profile={action} dm={scene.role === "DM"} busy={busy} />}
      </>}
    </form>}
    {result && <button type="button" className="button secondary" onClick={onClose}>Schließen</button>}
  </dialog>;
}

function ProfileEditor({ profile, sheet, busy, onSave, onCancel }: {
  profile?: AttackProfile; sheet?: CharacterSheet; busy: boolean;
  onSave: (values: object) => Promise<boolean>; onCancel: () => void;
}) {
  const [kind, setKind] = useState<AttackKind>(profile?.kind ?? "weapon");
  const [name, setName] = useState(profile?.name ?? "");
  const [usesSave, setUsesSave] = useState(Boolean(profile?.savingThrow));
  const weapons = [...new Map(sheet?.items.filter((item) => item.category === "weapon").map((item) => [item.itemId, item])).values()];
  const sources = kind === "weapon" ? weapons.map((item) => ({ id: item.itemId, name: item.name })) : sheet?.spells ?? [];

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const source = form.get("source") || null;
    await onSave({ profileId: profile?.id ?? null, profileRevision: profile?.revision ?? null,
      name, kind, attackBonus: Number(form.get("bonus")), damage: form.get("damage"), rangeCells: Number(form.get("reach")),
      saveAbility: usesSave ? form.get("saveAbility") : null, saveDc: usesSave ? Number(form.get("saveDc")) : null,
      halfOnSuccess: usesSave && form.has("halfOnSuccess"),
      itemId: kind === "weapon" ? source : null, spellId: kind === "spell" ? source : null });
  }

  return <form className="form-stack map-token-form" onSubmit={(event) => void save(event)}>
    <label>Angriffsart<select value={kind} onChange={(event) => setKind(event.target.value as AttackKind)}>
      {Object.entries(kindNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select></label>
    {sheet && kind !== "ability" && <label>{kind === "weapon" ? "Waffe aus Inventar" : "Bekannter Zauber"}
      <select key={kind} name="source" defaultValue={(kind === "weapon" ? profile?.itemId : profile?.spellId) ?? ""}
        onChange={(event) => { if (!name) setName(sources.find((entry) => entry.id === event.target.value)?.name ?? ""); }}>
        <option value="">Eigener Angriff ohne Verknüpfung</option>
        {sources.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
      </select>
    </label>}
    <label>Angriffsname<input name="name" value={name} onChange={(event) => setName(event.target.value)} maxLength={120} required /></label>
    <label>Auswertung<select value={usesSave ? "save" : "attack"} onChange={(event) => setUsesSave(event.target.value === "save")}>
      <option value="attack">Trefferwurf</option>
      <option value="save">Rettungswurf</option>
    </select></label>
    <div className="map-coordinate-grid">
      {usesSave ? <>
        <label>Rettungswurfattribut<select name="saveAbility" defaultValue={profile?.savingThrow?.ability ?? "dexterity"}>
          {Object.entries(abilityNames).map(([ability, [label]]) => <option value={ability} key={ability}>{label}</option>)}
        </select></label>
        <label>Schwierigkeitsgrad<input name="saveDc" type="number" min={1} max={99}
          defaultValue={profile?.savingThrow?.dc ?? 13} required /></label>
      </> : <label>Angriffsbonus<input name="bonus" type="number" min={-99} max={99} defaultValue={profile?.attackBonus ?? 0} required /></label>}
      <label>Reichweite in Feldern<input name="reach" type="number" min={1} max={1024} defaultValue={profile?.rangeCells ?? 1} required /></label>
    </div>
    {usesSave && <label className="checkbox"><input type="checkbox" name="halfOnSuccess"
      defaultChecked={profile?.savingThrow?.halfOnSuccess} /> Halber Schaden bei Erfolg</label>}
    <label>Schaden<input name="damage" defaultValue={profile?.damage ?? ""} placeholder="1d8+3" maxLength={16} required />
      <small>Würfel wie 1d8+3 oder fester Schaden wie 5</small>
    </label>
    <div className="form-actions">
      <button className="button primary" disabled={busy}>Angriff speichern</button>
      <button type="button" className="button secondary" onClick={onCancel} disabled={busy}>Abbrechen</button>
    </div>
  </form>;
}

function CharacterProfileEditor({ path, ...editor }: { path: string } & Parameters<typeof ProfileEditor>[0]) {
  const { data, error } = useResource<CharacterSheet>(path);
  if (error) return <Alert>{error}</Alert>;
  return data ? <ProfileEditor {...editor} sheet={data} /> : <Loading />;
}

export function AttackProfiles({ token, campaignId, run, busy }: {
  token: BattleToken; campaignId: string; run: RunMapCommand; busy: boolean;
}) {
  const [editing, setEditing] = useState<AttackProfile | "new">();
  const editor = {
    profile: editing === "new" ? undefined : editing,
    busy, onCancel: () => setEditing(undefined),
    onSave: async (values: object) => {
      const saved = await run("save_attack_profile", { tokenId: token.id, ...values });
      if (saved) setEditing(undefined);
      return saved;
    },
  };
  return <details className="panel map-settings map-attacks">
    <summary>Angriffe für {token.name}</summary>
    <ul className="attack-profiles">
      {token.attacks.filter((profile) => profile.editable).map((profile) => <li key={profile.id}>
        <strong>{profile.name}</strong>
        <small>{kindNames[profile.kind]} · {profile.savingThrow
          ? `${saveLabel(profile.savingThrow.ability)}-Rettungswurf SG ${profile.savingThrow.dc}`
          : signed(profile.attackBonus ?? 0)} · {profile.damage} · {profile.rangeCells}
          {profile.rangeCells === 1 ? " Feld" : " Felder"}{!profile.available && " · Derzeit nicht verfügbar"}</small>
        <div className="form-actions">
          <button type="button" className="text-button" disabled={busy} onClick={() => setEditing(profile)}>Bearbeiten</button>
          <button type="button" className="text-button" disabled={busy}
            onClick={() => void run("remove_attack_profile", { tokenId: token.id, profileId: profile.id, profileRevision: profile.revision })
              .then((saved) => { if (saved && editing !== "new" && editing?.id === profile.id) setEditing(undefined); })}>Entfernen</button>
        </div>
      </li>)}
    </ul>
    {editing ? token.characterId ?
      <CharacterProfileEditor key={editor.profile?.id ?? "new"} {...editor} path={`/campaigns/${campaignId}/characters/${token.characterId}`} /> :
      <ProfileEditor key={editor.profile?.id ?? "new"} {...editor} /> :
      <button type="button" className="button secondary" disabled={busy} onClick={() => setEditing("new")}>
        Angriff hinzufügen
      </button>}
  </details>;
}
