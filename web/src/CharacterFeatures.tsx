import { type CharacterFeature, type CharacterSheet } from "./api";
import { EmptyState } from "./ui";

export function FeatureList({ features }: { features: CharacterFeature[] }) {
  return <ul className="feature-list">{features.map((feature) => <li key={feature.id}>
    <div><strong>{feature.name}</strong>
      <small>Stufe {feature.level} · {feature.source === "subclass" ? "Subklasse" : "Klasse"}</small></div>
    <p>{feature.description}</p>
  </li>)}</ul>;
}

export function CharacterFeatures({ sheet }: { sheet: CharacterSheet }) {
  const values = Object.entries(sheet.featureValues);
  const classFeatures = sheet.features.filter((feature) => feature.source === "class").reverse();
  const subclassFeatures = sheet.features.filter((feature) => feature.source === "subclass").reverse();
  return <section className="panel form-stack">
    <h2 className="section-title">Fähigkeiten</h2>
    {values.length > 0 && <dl className="stat-rows">{values.map(([name, value]) => <div key={name}>
      <dt>{name}</dt><dd>{value}</dd>
    </div>)}</dl>}
    {sheet.features.length === 0 && <EmptyState>Für diese Figur sind keine Klassenfähigkeiten im Regelpaket hinterlegt.</EmptyState>}
    {classFeatures.length > 0 && <section>
      <h3>{sheet.className}</h3>
      <FeatureList features={classFeatures} />
    </section>}
    {subclassFeatures.length > 0 && <section>
      <h3>{sheet.subclass?.name}</h3>
      <FeatureList features={subclassFeatures} />
    </section>}
  </section>;
}
