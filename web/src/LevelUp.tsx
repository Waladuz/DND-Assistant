import { useState, type FormEvent } from "react";
import { api, ApiError, errorMessage, type CharacterSheet, type LevelUpPreview } from "./api";
import { FeatureList } from "./CharacterFeatures";
import { abilityNames } from "./CharacterStats";
import { type RunAction } from "./Play";
import { Alert, EmptyState } from "./ui";

type Choices = { roll: number | null; subclassCode: string | null; abilityIncreases?: Record<string, number> };

function AbilitySelectors({ options, pair, disabled }: { options: string[]; pair: boolean; disabled: boolean }) {
  const [primary, setPrimary] = useState("");
  const labels: Record<string, string[]> = abilityNames;
  return <div className="dm-form-grid">
    <label>{pair ? "Erstes Attribut (+1)" : "Attribut (+2)"}
      <select name="primaryAbility" value={primary} onChange={(event) => setPrimary(event.target.value)} required disabled={disabled}>
        <option value="">Auswählen</option>
        {options.map((code) => <option key={code} value={code}>{labels[code][0]}</option>)}
      </select>
    </label>
    {pair && <label>Zweites Attribut (+1)
      <select name="secondaryAbility" key={primary} defaultValue="" required disabled={disabled || !primary}>
        <option value="">Auswählen</option>
        {options.filter((code) => code !== primary).map((code) => <option key={code} value={code}>{labels[code][0]}</option>)}
      </select>
    </label>}
  </div>;
}

export function LevelUpPanel({ sheet, path, csrf, run, refresh, busy }: {
  sheet: CharacterSheet; path: string; csrf: string; run: RunAction; refresh: () => void; busy: boolean;
}) {
  const [method, setMethod] = useState("fixed");
  const [subclass, setSubclass] = useState("");
  const [improvement, setImprovement] = useState("table");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<{ choices: Choices; result: LevelUpPreview }>();
  const setup = sheet.advancement;
  if (!setup) return null;
  const disabled = pending || busy;
  const selectedSubclass = setup.subclassOptions.find((option) => option.code === subclass);
  const candidateAbilities = Object.keys(abilityNames).filter((code) => sheet.abilities[code]?.score <= 19);
  const singleAbilities = candidateAbilities.filter((code) => sheet.abilities[code].score <= 18);

  async function prepare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const choices: Choices = { roll: method === "roll" ? Number(form.get("roll")) : null, subclassCode: subclass || null };
    if (improvement === "single") choices.abilityIncreases = { [String(form.get("primaryAbility"))]: 2 };
    if (improvement === "pair") choices.abilityIncreases = {
      [String(form.get("primaryAbility"))]: 1, [String(form.get("secondaryAbility"))]: 1,
    };
    setPending(true);
    setPreview(undefined);
    setError("");
    try {
      const result = await api<LevelUpPreview>(`${path}/level-up/preview`, {
        method: "POST", csrf, body: { ...choices, expectedRevision: sheet.hp.revision },
      });
      setPreview({ choices, result });
    } catch (problem) {
      setError(errorMessage(problem));
      if (problem instanceof ApiError && problem.code === "revision_conflict") refresh();
    } finally { setPending(false); }
  }

  const result = preview?.result;
  const slotChanges = result?.after.slots.flatMap((maximum, index) => {
    const previous = result.before.slots[index];
    return maximum === previous ? [] : [{ level: index + 1, previous, maximum }];
  });
  return <section className="panel form-stack">
    <h2 className="section-title">Stufenaufstieg</h2>
    <p className="source-note">{sheet.campaign.rulesetLabel}</p>
    {setup.reason ? <EmptyState>{setup.reason}</EmptyState> : <form className="form-stack" onSubmit={prepare}
      onChange={() => { setPreview(undefined); setError(""); }}>
      <p>Stufe {sheet.level} → {setup.nextLevel}</p>
      <label>Trefferpunkte beim Aufstieg<select value={method} disabled={disabled}
        onChange={(event) => setMethod(event.target.value)}>
        <option value="fixed">Fester Klassenwert</option><option value="roll">Würfelergebnis eintragen</option>
      </select></label>
      {method === "roll" && <label>Würfelergebnis (W{setup.hitDie})<input name="roll" type="number" min={1}
        max={setup.hitDie ?? undefined} required disabled={disabled} /></label>}
      {setup.subclassOptions.length > 0 && <label>Subklasse<select value={subclass} required disabled={disabled}
        onChange={(event) => setSubclass(event.target.value)}>
        <option value="">Auswählen</option>
        {setup.subclassOptions.map((option) => <option key={option.code} value={option.code}>{option.name}</option>)}
      </select></label>}
      {!result && selectedSubclass && selectedSubclass.features.length > 0 && <section>
        <h3>{selectedSubclass.name}</h3>
        <FeatureList features={selectedSubclass.features} />
      </section>}
      {setup.abilityImprovement && <>
        <label>Attributsverbesserung<select value={improvement} disabled={disabled}
          onChange={(event) => setImprovement(event.target.value)}>
          <option value="table">Talent am Spieltisch wählen</option>
          <option value="single" disabled={singleAbilities.length === 0}>+2 auf ein Attribut</option>
          <option value="pair" disabled={candidateAbilities.length < 2}>+1 auf zwei Attribute</option>
        </select></label>
        {improvement !== "table" && <AbilitySelectors key={improvement} pair={improvement === "pair"} disabled={disabled}
          options={improvement === "pair" ? candidateAbilities : singleAbilities} />}
      </>}
      <div className="form-actions"><button className="button secondary" disabled={disabled}>Vorschau berechnen</button></div>
    </form>}
    {error && <Alert>{error}</Alert>}
    {preview && result && <section className="form-stack" aria-label="Vorschau des Stufenaufstiegs">
      <h3>Vorschau</h3>
      <dl className="stat-rows">
        <div><dt>Maximale TP</dt><dd>{result.before.hpMax} → {result.after.hpMax} (+{result.hpGain})</dd></div>
        <div><dt>TP für die neue Stufe</dt><dd>{result.baseHp} + ({result.constitutionModifier} Konstitution), mindestens 1</dd></div>
        {result.retroactiveHp > 0 && <div><dt>TP aus früheren Stufen</dt><dd>+{result.retroactiveHp}</dd></div>}
        <div><dt>Aktuelle TP</dt><dd>{result.after.hpCurrent}</dd></div>
        <div><dt>Übungsbonus</dt><dd>+{result.before.proficiency} → +{result.after.proficiency}</dd></div>
        {result.abilityChanges.map(({ code, before, after }) => <div key={code}>
          <dt>{abilityNames[code as keyof typeof abilityNames][0]}</dt><dd>{before} → {after}</dd>
        </div>)}
        {slotChanges?.map(({ level, previous, maximum }) => <div key={level}>
          <dt>Zauberplätze Grad {level}</dt><dd>{previous} → {maximum}</dd>
        </div>)}
        {result.progressionChanges.map(({ name, before, after }) => <div key={name}>
          <dt>{name}</dt><dd>{before ? `${before} → ${after}` : after}</dd>
        </div>)}
      </dl>
      {result.newFeatures.length > 0 && <section>
        <h4>Neue Fähigkeiten</h4>
        <FeatureList features={result.newFeatures} />
      </section>}
      {result.slotsOverridden && <p className="source-note">Der Bogen verwendet die manuell gesetzten Platzlimits.</p>}
      {setup.canApply ? <div className="form-actions"><button type="button" className="button primary" disabled={disabled}
        onClick={() => void run("level_up", preview.choices, result.expectedRevision)}>Stufenaufstieg anwenden</button></div> :
        <p className="source-note">Die Spielleitung speichert den Aufstieg.</p>}
    </section>}
    {setup.canApply && setup.undoLevel !== null && <div className="form-actions">
      <button type="button" className="button secondary" disabled={disabled}
        onClick={() => void run("undo_level_up", {})}>Stufenaufstieg zurücknehmen</button>
      <span className="source-note">Zurück auf Stufe {setup.undoLevel}</span>
    </div>}
  </section>;
}
