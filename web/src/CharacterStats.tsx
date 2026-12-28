import { useState, type FormEvent } from "react";
import { type CharacterSheet } from "./api";
import { CharacterOriginFields, originalClassName, readOrigin, skillNames } from "./CharacterOrigin";
import { conditionNames, type RunAction } from "./Play";
import { Alert } from "./ui";

export const abilityNames = {
  strength: ["Stärke", "STÄ"], dexterity: ["Geschicklichkeit", "GES"], constitution: ["Konstitution", "KON"],
  intelligence: ["Intelligenz", "INT"], wisdom: ["Weisheit", "WEI"], charisma: ["Charisma", "CHA"],
};

type ValueField = { key: string; label: string; value: number | null; required?: boolean; calculated?: number };

function NumberFields({ fields, prefix = "" }: { fields: ValueField[]; prefix?: string }) {
  return <div className="dm-form-grid">
    {fields.map(({ key, label, value, required, calculated }) => <label key={key}>{label}
      <input name={`${prefix}${key}`} type="number" step={1} defaultValue={value ?? ""} required={required}
        placeholder={calculated === undefined ? undefined : `Berechnet ${calculated >= 0 ? "+" : ""}${calculated}`} />
    </label>)}
  </div>;
}

function changedNumbers(form: FormData, fields: ValueField[], prefix = "") {
  const changes: Record<string, number | null> = {};
  for (const field of fields) {
    const raw = form.get(`${prefix}${field.key}`);
    if (typeof raw !== "string") continue;
    const value = raw === "" ? null : Number(raw);
    if (value !== field.value) changes[field.key] = value;
  }
  return changes;
}

export function CharacterStatsEditor({ sheet, run, busy, onClose }: {
  sheet: CharacterSheet; run: RunAction; busy: boolean; onClose: () => void;
}) {
  const [snapshot, setSnapshot] = useState(sheet);
  const [error, setError] = useState("");
  const stale = snapshot.hp.revision !== sheet.hp.revision;
  const editing = snapshot.editing;
  if (!editing) return null;
  const origin = { className: snapshot.className, species: snapshot.species, classCode: editing.classCode,
    subclassCode: editing.subclassCode, classSkills: editing.classSkills };
  const basics = [
    { key: "hpCurrent", label: "Aktuelle TP", value: snapshot.hp.current, required: true },
    { key: "hpMax", label: "Maximale TP", value: snapshot.hp.maximum, required: true },
    { key: "tempHp", label: "Temporäre TP", value: snapshot.play.tempHp, required: true },
    { key: "baseAc", label: "Basis-Rüstungsklasse", value: snapshot.baseAc },
    { key: "initiative", label: "Initiative", value: snapshot.initiative },
    { key: "speed", label: "Bewegungsrate", value: snapshot.speed },
    { key: "experience", label: "Erfahrungspunkte", value: snapshot.experience },
  ];
  const groups = [
    { key: "abilities", title: "Attribute", fields: Object.entries(abilityNames).map(([key, [label]]) => (
      { key, label, value: snapshot.abilities[key]?.score ?? null }
    )) },
    { key: "skills", title: "Fertigkeiten", fields: Object.entries(skillNames).map(([key, label]) => (
      { key, label, value: editing.skillOverrides[key] ?? null, calculated: editing.calculatedSkills[key] }
    )) },
    { key: "savingThrows", title: "Rettungswürfe", fields: Object.entries(abilityNames).map(([key, [label]]) => (
      { key, label: `Rettungswurf ${label}`, value: editing.saveOverrides[key] ?? null, calculated: editing.calculatedSaves[key] }
    )) },
  ];

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (stale || busy) return;
    const form = new FormData(event.currentTarget);
    const changes: Record<string, unknown> = changedNumbers(form, basics);
    const selection = readOrigin(form);
    const classChanged = selection.className !== originalClassName(editing!, origin);
    if (classChanged) changes.className = selection.className;
    if (classChanged || (form.has("subclassCode") && selection.subclassCode !== origin.subclassCode)) {
      changes.subclassCode = selection.subclassCode;
    }
    if (selection.species !== (origin.species?.trim() || null)) changes.species = selection.species;
    if (classChanged || (form.has("hasClassSkillChoices") && selection.classSkills.join() !== origin.classSkills.slice().sort().join())) {
      changes.classSkills = selection.classSkills;
    }
    for (const group of groups) {
      const values = changedNumbers(form, group.fields, `${group.key}.`);
      if (Object.keys(values).length) changes[group.key] = values;
    }
    const conditions = form.getAll("conditions").map(String).sort();
    if (conditions.join() !== snapshot.play.conditions.slice().sort().join()) changes.conditions = conditions;
    if (!Object.keys(changes).length) {
      setError("Ändere mindestens einen Wert.");
      return;
    }
    setError("");
    if (await run("edit_stats", { changes }, snapshot.hp.revision)) onClose();
  }

  return <section className="panel" aria-labelledby="character-stats-title">
    <h2 className="section-title" id="character-stats-title">Statuswerte bearbeiten</h2>
    {stale && <div className="form-stack">
      <Alert>Der Charakter wurde inzwischen geändert. Lade die aktuellen Werte in dieses Formular.</Alert>
      <button type="button" className="button secondary" onClick={() => { setSnapshot(sheet); setError(""); }}>
        Aktuelle Werte übernehmen
      </button>
    </div>}
    <form className="dm-editor" key={snapshot.hp.revision} onSubmit={(event) => void save(event)}>
      <CharacterOriginFields options={editing} kind={snapshot.kind} level={snapshot.level ?? 0} current={origin} />
      <fieldset><legend>Grundwerte</legend>
        <NumberFields fields={basics} />
        <p className="source-note">Beim Senken des Maximums können die aktuellen TP bis zum neuen Maximum sinken.</p>
      </fieldset>
      {groups.map((group) => <fieldset key={group.key}><legend>{group.title}</legend>
        {group.key !== "abilities" && <p className="source-note">Leere Felder verwenden den berechneten Bonus.</p>}
        <NumberFields fields={group.fields} prefix={`${group.key}.`} />
      </fieldset>)}
      <fieldset><legend>Zustände</legend><div className="dm-form-grid">
        {Object.entries(conditionNames).map(([key, label]) => <label className="checkbox" key={key}>
          <input type="checkbox" name="conditions" value={key} defaultChecked={snapshot.play.conditions.includes(key)} />
          {label}
        </label>)}
      </div></fieldset>
      {error && <Alert>{error}</Alert>}
      <div className="form-actions">
        <button className="button primary" disabled={busy || stale}>{busy ? "Speichert …" : "Statuswerte speichern"}</button>
        <button type="button" className="button secondary" disabled={busy} onClick={onClose}>Abbrechen</button>
      </div>
    </form>
  </section>;
}
