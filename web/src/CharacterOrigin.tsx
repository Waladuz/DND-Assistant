import { useState } from "react";
import { type CharacterOptions } from "./api";

export const skillNames: Record<string, string> = {
  acrobatics: "Akrobatik", animal_handling: "Mit Tieren umgehen", arcana: "Arkane Kunde", athletics: "Athletik",
  deception: "Täuschen", history: "Geschichte", insight: "Motiv erkennen", intimidation: "Einschüchtern",
  investigation: "Nachforschungen", medicine: "Heilkunde", nature: "Naturkunde", perception: "Wahrnehmung",
  performance: "Auftreten", persuasion: "Überzeugen", religion: "Religion", sleight_of_hand: "Fingerfertigkeit",
  stealth: "Heimlichkeit", survival: "Überleben",
};

type Origin = { className: string | null; species: string | null; subclassCode: string | null; classSkills: string[] };
type ExistingOrigin = Origin & { classCode: string };
const custom = "__custom__";

export function selectedClass(options: CharacterOptions, current?: ExistingOrigin) {
  const option = options.classOptions.find((entry) => entry.code === current?.classCode);
  return option?.code ?? (current?.className ? custom : "");
}

export function originalClassName(options: CharacterOptions, current: ExistingOrigin) {
  const selected = selectedClass(options, current);
  return selected === custom ? current.className?.trim() || null : selected || null;
}

export function readOrigin(form: FormData): Origin {
  const classChoice = form.get("classChoice");
  const speciesChoice = form.get("speciesChoice");
  return {
    className: String((classChoice === custom ? form.get("customClass") : classChoice) ?? "").trim() || null,
    species: String((speciesChoice === custom ? form.get("customSpecies") : speciesChoice) ?? "").trim() || null,
    subclassCode: String(form.get("subclassCode") ?? "") || null,
    classSkills: form.getAll("classSkills").map(String).sort(),
  };
}

export function CharacterOriginFields({ options, kind, level, current }: {
  options: CharacterOptions; kind: string; level: number; current?: ExistingOrigin;
}) {
  const initialClass = selectedClass(options, current);
  const [pickedClass, setPickedClass] = useState(initialClass);
  const [chosenSkills, setChosenSkills] = useState(current?.classSkills ?? []);
  const [species, setSpecies] = useState(() => {
    if (!current?.species) return "";
    return [...options.coreSpecies, ...options.additionalSpecies].includes(current.species) ? current.species : custom;
  });
  const customAllowed = kind === "npc" || options.customClassForPlayer;
  const keepExistingClass = initialClass === custom && current !== undefined;
  const classChoice = pickedClass === custom && !customAllowed && !keepExistingClass ? "" : pickedClass;
  const classOption = options.classOptions.find((entry) => entry.code === classChoice);
  const training = classOption ?? (classChoice === custom && keepExistingClass
    ? options.classOptions.find((entry) => entry.code === current?.classCode.split(" (")[0]) : undefined);
  const subclasses = classOption?.subclasses.filter((option) => level >= option.unlockLevel) ?? [];
  const originalSubclass = classChoice === initialClass ? current?.subclassCode : undefined;
  const keepOriginalSubclass = originalSubclass && !subclasses.some((option) => option.code === originalSubclass);

  return <>
    <fieldset><legend>Klasse und Spezies</legend><div className="dm-form-grid">
      <label>Klasse<select name="classChoice" value={classChoice} required={!customAllowed && (!current || !!current.className)}
        onChange={(event) => {
          setPickedClass(event.target.value);
          setChosenSkills(event.target.value === initialClass ? current?.classSkills ?? [] : []);
        }}>
        <option value="">Auswählen</option>
        {options.classOptions.map((entry) => <option key={entry.code} value={entry.code}>{entry.name}</option>)}
        {(customAllowed || keepExistingClass) && <option value={custom}>
          {keepExistingClass ? "Eigene oder importierte Klasse" : "Eigene Klasse"}
        </option>}
      </select></label>
      {classChoice === custom && <label>Klassenname<input name="customClass" maxLength={100} required
        readOnly={!customAllowed} defaultValue={keepExistingClass ? current?.className ?? "" : ""} /></label>}
      {subclasses.length > 0 && <label>Subklasse
        <select name="subclassCode" key={`${classChoice}-${subclasses.map((option) => option.code).join(",")}`}
          defaultValue={originalSubclass ?? ""} required={kind === "pc" && (!current || classChoice !== initialClass || !!originalSubclass)}>
          <option value="">Auswählen</option>
          {keepOriginalSubclass && <option value={originalSubclass}>Bisherige Subklasse beibehalten</option>}
          {subclasses.map((option) => <option key={option.code} value={option.code}>{option.name}</option>)}
        </select>
      </label>}
      <label>Spezies<select name="speciesChoice" value={species} onChange={(event) => setSpecies(event.target.value)}>
        <option value="">Auswählen</option>
        <optgroup label="Grundregelwerk">{options.coreSpecies.map((name) => <option key={name}>{name}</option>)}</optgroup>
        <optgroup label="Weitere offizielle Spezies">{options.additionalSpecies.map((name) => <option key={name}>{name}</option>)}</optgroup>
        <option value={custom}>Eigene Spezies</option>
      </select></label>
      {species === custom && <label>Name der Spezies<input name="customSpecies" maxLength={100} required
        defaultValue={current?.species ?? ""} /></label>}
    </div></fieldset>
    {training && <fieldset><legend>Klassenfertigkeiten</legend>
      <input type="hidden" name="hasClassSkillChoices" value="true" />
      <p className="source-note">Ausgewählt {chosenSkills.length} von {training.skillLimit}</p>
      <div className="dm-form-grid">
        {[...new Set([...training.skills, ...chosenSkills])].map((skill) => {
          const checked = chosenSkills.includes(skill);
          return <label className="checkbox" key={skill}>
            <input type="checkbox" name="classSkills" value={skill} checked={checked}
              disabled={!checked && chosenSkills.length >= training.skillLimit}
              onChange={() => setChosenSkills(checked ? chosenSkills.filter((entry) => entry !== skill) : [...chosenSkills, skill])} />
            {skillNames[skill]}
          </label>;
        })}
      </div>
    </fieldset>}
  </>;
}
