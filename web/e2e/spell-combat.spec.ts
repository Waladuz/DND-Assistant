import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("a spell on the battle map spends the selected slot and resolves the saving throw", async ({ page }) => {
  const run = process.env.VTT_E2E_RUN;
  const password = process.env.VTT_E2E_PASSWORD;
  const origin = process.env.VTT_E2E_ORIGIN;
  if (!run || !password || !origin) throw new Error("Seed the synthetic browser database before running Playwright.");

  await page.goto("/");
  await page.getByLabel("Benutzername").fill(`dm-${run}`);
  await page.getByLabel("Passwort").fill(password);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
  await page.getByRole("button", { name: "Neue Kampagne" }).waitFor();
  const session = await page.request.get("/api/v1/session");
  expect(session.ok()).toBe(true);
  const headers = { Origin: origin, "X-CSRF-Token": (await session.json()).csrfToken };
  const campaignId = randomUUID();
  const campaignPath = `/campaigns/${campaignId}`;
  const apiPath = `/api/v1${campaignPath}`;
  async function post(path: string, data: object) {
    const response = await page.request.post(path, { headers, data });
    expect(response.ok(), path).toBe(true);
  }

  await post("/api/v1/campaigns", { id: campaignId, name: `Zauberkampf ${run}`, rulesetCode: "srd-5.2.1" });
  const casterId = randomUUID();
  const casterPath = `${apiPath}/characters/${casterId}`;
  await post(`${apiPath}/characters`, {
    id: casterId, name: "Kartenzauberer", kind: "pc", className: "sorcerer", subclassCode: "draconic", species: "Tiefling",
    level: 3, hpMax: 16, armorClass: 12,
    abilities: { strength: 8, dexterity: 12, constitution: 14, intelligence: 10, wisdom: 10, charisma: 16 },
  });
  const spellId = randomUUID();
  await post(`${apiPath}/dm/library/spells`, {
    id: spellId, name: "Hellish Rebuke", level: 1, school: "Hervorrufung", castingTime: "Reaktion",
    range: "60 ft", duration: "Sofort", description: "Zauber für den synthetischen Kartenkampftest.",
  });
  await post(`${casterPath}/actions`, {
    action: "assign_spell", payload: { spellId }, expectedRevision: 0, operationId: randomUUID(),
  });
  const targetId = randomUUID();
  await post(`${apiPath}/dm/library/monsters`, {
    id: targetId, name: "Übungsgegner", hpMax: 40, armorClass: 12, dexterity: 12, speed: 30,
    experience: 0, notes: "", actions: [],
  });
  const mapId = randomUUID();
  const picture = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 160;
    canvas.height = 120;
    const context = canvas.getContext("2d")!;
    context.fillStyle = "#39443a";
    context.fillRect(0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/png").split(",")[1]!;
  });
  const uploaded = await page.request.post(`${apiPath}/maps`, { headers, multipart: {
    id: mapId, name: "Zauberkarte", image: { name: "probe.png", mimeType: "image/png", buffer: Buffer.from(picture, "base64") },
  } });
  expect(uploaded.ok()).toBe(true);
  for (const [expectedRevision, kind, subjectId] of [[0, "character", casterId], [1, "monster", targetId]] as const) {
    await post(`${apiPath}/maps/${mapId}/commands`, {
      action: "add_token", payload: { kind, subjectId }, expectedRevision, operationId: randomUUID(),
    });
  }

  await page.goto(`${campaignPath}/maps/${mapId}`);
  await page.getByLabel("Token auswählen").selectOption({ label: "Kartenzauberer" });
  await page.getByRole("button", { name: "Angriff starten" }).click();
  await page.getByLabel("Angriffsziel").selectOption({ label: "Übungsgegner" });
  const dialog = page.getByRole("dialog", { name: "Angriff auf Übungsgegner" });
  await dialog.getByRole("radio", { name: /Hellish Rebuke/ }).check();
  await dialog.getByRole("combobox", { name: "Zauberplatz", exact: true }).selectOption("2");
  await dialog.getByLabel("Rettungswurfbonus des Ziels (optional)").fill("99");
  await dialog.getByRole("button", { name: "Rettungswurf würfeln" }).click();
  await expect(dialog.getByRole("heading", { name: "Rettungswurf gelungen" })).toBeVisible();
  await expect(dialog.getByText("Grad 2 · 1 frei", { exact: true })).toBeVisible();
  const sheet = await page.request.get(casterPath);
  expect(sheet.ok()).toBe(true);
  expect((await sheet.json()).play.slots[1]).toEqual({ level: 2, maximum: 2, remaining: 1 });

  await page.goto(`${campaignPath}/dm?tab=library`);
  await page.getByRole("button", { name: "Zauber", exact: true }).click();
  await page.getByRole("button", { name: "Hellish Rebuke", exact: true }).click();
  const rule = page.getByRole("group", { name: "Kampfregel" });
  await expect(rule.getByText(/Geschicklichkeit-Rettungswurf.*2d10/)).toBeVisible();
  await rule.getByLabel("Auswertung auf der Karte").selectOption("save");
  await rule.getByLabel("Schaden", { exact: true }).fill("1d4");
  await rule.getByLabel("Rettungswurfattribut").selectOption("wisdom");
  await page.getByRole("button", { name: "Zauber speichern" }).click();
  await expect(page.getByRole("status").getByText("Zauber gespeichert.")).toBeVisible();
  await expect(rule.getByLabel("Rettungswurfattribut")).toHaveValue("wisdom");

  await page.goto(`${campaignPath}/maps/${mapId}`);
  await page.getByLabel("Token auswählen").selectOption({ label: "Kartenzauberer" });
  await page.getByRole("button", { name: "Angriff starten" }).click();
  await page.getByLabel("Angriffsziel").selectOption({ label: "Übungsgegner" });
  await expect(dialog.getByRole("radio", { name: /Hellish Rebuke.*Weisheit-Rettungswurf.*1d4/ })).toBeVisible();
});
