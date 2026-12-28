import { expect, test } from "@playwright/test";

test("DM creates and runs an encounter with independent monster instances", async ({ page }) => {
  const run = process.env.VTT_E2E_RUN;
  const password = process.env.VTT_E2E_PASSWORD;
  if (!run || !password) throw new Error("Seed the synthetic browser database before running Playwright.");
  await page.goto("/");
  await page.getByLabel("Benutzername").fill(`dm-${run}`);
  await page.getByLabel("Passwort").fill(password);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
  await page.getByRole("link", { name: new RegExp(`Nebelpfad ${run}`) }).click();
  await page.getByRole("link", { name: "DM-Dashboard", exact: true }).click();
  await expect(page.getByRole("link", { name: /Alter Turm/ })).toBeVisible();

  await page.getByRole("link", { name: `Nebelpfad ${run}`, exact: true }).click();
  await page.getByRole("link", { name: "Charakter anlegen", exact: true }).click();
  await page.getByLabel("Name", { exact: true }).fill("Torwache im Test");
  await page.getByRole("combobox", { name: "Typ", exact: true }).selectOption("npc");
  await page.getByRole("combobox", { name: "Klasse", exact: true }).selectOption("fighter");
  await page.getByRole("combobox", { name: "Spezies", exact: true }).selectOption("Elf");
  await page.getByRole("checkbox", { name: "Athletik", exact: true }).check();
  await page.getByLabel("Bewegungsrate", { exact: true }).fill("25");
  await page.getByRole("button", { name: "Charakter anlegen", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Torwache im Test" })).toBeVisible();
  await expect(page.getByText("Athletik", { exact: true }).locator("..")).toContainText("+2");
  await expect(page.getByText("25", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Werte bearbeiten", exact: true }).click();
  await page.getByRole("combobox", { name: "Klasse", exact: true }).selectOption("wizard");
  await page.getByRole("combobox", { name: "Spezies", exact: true }).selectOption("Goliath");
  await page.getByRole("checkbox", { name: "Arkane Kunde", exact: true }).check();
  await page.getByLabel("Maximale TP", { exact: true }).fill("22");
  await page.getByLabel("Aktuelle TP", { exact: true }).fill("17");
  await page.getByLabel("Temporäre TP", { exact: true }).fill("3");
  await page.getByLabel("Basis-Rüstungsklasse", { exact: true }).fill("15");
  await page.getByLabel("Stärke", { exact: true }).fill("16");
  await page.getByLabel("Athletik", { exact: true }).fill("7");
  await page.getByRole("button", { name: "Statuswerte speichern", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Statuswerte gespeichert");
  const hp = page.getByRole("progressbar", { name: "Aktuelle Trefferpunkte" });
  await expect(hp).toHaveAttribute("value", "17");
  await expect(hp).toHaveAttribute("max", "22");
  await expect(page.getByText(/Goliath · Magier/)).toBeVisible();
  await expect(page.getByText("+7", { exact: true })).toBeVisible();
  await page.reload();
  await expect(hp).toHaveAttribute("value", "17");
  await expect(page.getByText("+3 temporäre TP", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Verlauf", exact: true }).click();
  await expect(page.getByText("Statuswerte gespeichert · TP 10/10 → 17/22", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Werte bearbeiten", exact: true }).click();
  await page.getByRole("button", { name: "Deaktivieren", exact: true }).click();
  await expect(page.getByText("Deaktiviert", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Reaktivieren", exact: true }).click();
  await expect(page.getByText("Deaktiviert", { exact: true })).toHaveCount(0);
  await page.getByRole("link", { name: `Nebelpfad ${run}`, exact: true }).click();
  await page.getByRole("link", { name: "DM-Dashboard", exact: true }).click();

  await page.getByRole("button", { name: "Monster", exact: true }).click();
  await page.getByRole("button", { name: "Monster anlegen", exact: true }).click();
  await page.getByLabel("Name", { exact: true }).fill("Nachtgeist im Test");
  await page.getByRole("button", { name: "Aktion hinzufügen" }).click();
  await page.getByLabel("Aktionsname", { exact: true }).fill("Windstoß");
  await page.getByRole("button", { name: "Monster speichern", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Monster gespeichert." })).toBeVisible();

  await page.getByRole("button", { name: "Stammdaten", exact: true }).click();
  await page.getByRole("button", { name: "Zauber", exact: true }).click();
  const spells = page.getByRole("region", { name: "Zauber – Ergebnisse" });
  await expect(spells.getByRole("button", { name: /^Testzauber \d{3}$/ })).toHaveCount(85);
  await expect(spells.getByRole("button", { name: "Funkenspur", exact: true })).toHaveCount(1);
  expect(await spells.evaluate((panel) => panel.scrollHeight > panel.clientHeight)).toBe(true);
  const lastSpell = spells.getByRole("button", { name: "Testzauber 085", exact: true });
  await lastSpell.scrollIntoViewIfNeeded();
  expect(await spells.evaluate((panel) => panel.scrollTop)).toBeGreaterThan(0);
  await lastSpell.click();
  await expect(page.getByRole("heading", { name: "Testzauber 085", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Begegnungen", exact: true }).click();
  await page.getByRole("button", { name: "Neue Begegnung", exact: true }).click();
  await page.getByLabel("Name der Begegnung").fill("Probe am Tor");
  await page.getByRole("button", { name: "Begegnung anlegen", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Probe am Tor" })).toBeVisible();
  await page.getByRole("combobox", { name: "Charakter", exact: true }).selectOption({ label: "Torwache im Test" });
  await page.getByRole("button", { name: "Hinzufügen", exact: true }).click();
  await expect(page.getByRole("link", { name: "Torwache im Test" })).toBeVisible();
  await page.getByRole("combobox", { name: "Typ", exact: true }).selectOption("monster");
  await page.getByRole("combobox", { name: "Monster", exact: true }).selectOption({ label: "Nachtgeist im Test" });
  await page.getByLabel("Anzahl").fill("2");
  await page.getByRole("button", { name: "Hinzufügen", exact: true }).click();
  await expect(page.getByText("Nachtgeist im Test · 3", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Fehlende Initiative würfeln", exact: true }).click();
  await expect(page.getByRole("button", { name: "Begegnung starten" })).toBeEnabled();

  const stale = await page.context().newPage();
  await stale.goto(page.url());
  await expect(stale.getByRole("button", { name: "Begegnung starten" })).toBeEnabled();
  await page.getByRole("button", { name: "Begegnung starten" }).click();
  await expect(page.getByRole("status")).toHaveText("Runde 1");
  await stale.getByRole("button", { name: "Begegnung starten" }).click();
  await expect(stale.getByRole("alert")).toContainText("inzwischen geändert");
  await expect(stale.getByRole("status")).toHaveText("Runde 1");
  await stale.close();

  await page.getByLabel("TP für Nachtgeist im Test · 2", { exact: true }).fill("4");
  await page.getByRole("listitem").filter({ hasText: "Nachtgeist im Test · 2" })
    .getByRole("button", { name: "TP speichern" }).click();
  await expect(page.getByLabel("TP für Nachtgeist im Test · 2", { exact: true })).toHaveValue("4");
  await expect(page.getByLabel("TP für Nachtgeist im Test · 3", { exact: true })).toHaveValue("10");
  for (let turn = 0; turn < 3; turn++) {
    await page.getByRole("button", { name: "Nächster Zug" }).click();
  }
  await expect(page.getByRole("status")).toHaveText("Runde 2");
  await page.getByRole("button", { name: "Begegnung beenden" }).click();
  await page.getByRole("button", { name: "Ende bestätigen" }).click();
  await expect(page.getByText("Beendet", { exact: true })).toBeVisible();

  await page.getByRole("link", { name: "DM-Dashboard", exact: true }).click();
  await page.getByRole("link", { name: `Nebelpfad ${run}`, exact: true }).click();
  await page.getByRole("link", { name: "Charakter anlegen", exact: true }).click();
  await page.getByLabel("Name", { exact: true }).fill("Figur zum Löschen");
  await page.getByRole("button", { name: "Charakter anlegen", exact: true }).click();
  await page.getByRole("button", { name: "Werte bearbeiten", exact: true }).click();
  await page.getByRole("button", { name: "Charakter löschen", exact: true }).click();
  await page.getByRole("button", { name: "Endgültig löschen", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Charaktere und NSCs", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: /Figur zum Löschen/ })).toHaveCount(0);
});
