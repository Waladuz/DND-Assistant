import { randomBytes } from "node:crypto";
import { devices, expect, test } from "@playwright/test";

test("DM and player use character actions and share a journal", async ({ browser, page }, info) => {
  const run = process.env.VTT_E2E_RUN;
  const password = process.env.VTT_E2E_PASSWORD;
  if (!run || !password) throw new Error("Seed the synthetic browser database before running Playwright.");
  const playerName = "Test-Spielerin";
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.name));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Willkommen am Spieltisch" })).toBeVisible();
  await page.screenshot({ path: info.outputPath("login-desktop.png") });
  await page.getByLabel("Benutzername").fill(`dm-${run}`);
  await page.getByLabel("Passwort").fill(password);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
  await page.getByRole("link", { name: new RegExp(`Nebelpfad ${run}`) }).click();
  await page.getByRole("link", { name: /Ilyra Mooswacht/ }).click();
  await expect(page.getByRole("heading", { name: "Ilyra Mooswacht" })).toBeVisible();
  await page.getByRole("link", { name: `Nebelpfad ${run}` }).click();
  await page.getByRole("link", { name: "Kampagne verwalten" }).click();
  await page.getByRole("button", { name: "Einladung erstellen" }).click();
  const invitation = page.getByLabel("Einladungslink");
  await expect(invitation).toBeVisible();
  const url = await invitation.inputValue();

  const mobile = await browser.newContext({ ...devices["Pixel 7"], defaultBrowserType: undefined });
  try {
    const player = await mobile.newPage();
    player.on("pageerror", (error) => errors.push(error.name));
    await player.goto(url);
    await expect(player.getByRole("heading", { name: `Nebelpfad ${run}` })).toBeVisible();
    await player.getByLabel("Anzeigename").fill(playerName);
    await player.getByLabel("Benutzername").fill(`player-${randomBytes(6).toString("hex")}`);
    await player.getByLabel("Passwort").fill(randomBytes(24).toString("hex"));
    await player.getByRole("button", { name: "Einladung annehmen" }).click();
    await expect(player.getByText("Die Spielleitung hat dir noch keinen Charakter freigegeben.")).toBeVisible();

    await page.getByRole("button", { name: "Aktualisieren" }).click();
    const grant = page.getByRole("group", { name: new RegExp(playerName) })
      .getByRole("checkbox", { name: "Ilyra Mooswacht" });
    await grant.click();
    await expect(grant).toBeChecked();
    await expect(page.getByRole("status")).toContainText("Charakter freigegeben.");
    await player.reload();
    await player.getByRole("link", { name: /Ilyra Mooswacht/ }).click();
    await expect(player.getByRole("heading", { name: "Ilyra Mooswacht" })).toBeVisible();
    await expect(player.getByRole("link", { name: /Rowan Kieselgrund/ })).toHaveCount(0);
    expect(await player.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await player.screenshot({ path: info.outputPath("character-mobile.png"), fullPage: true });

    const tab = await mobile.newPage();
    await tab.setViewportSize({ width: 820, height: 1180 });
    await tab.goto(player.url());
    await tab.getByRole("button", { name: "Trefferpunkte ändern" }).click();
    expect(await tab.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await tab.getByLabel("Neue Trefferpunkte").fill("8");
    await player.getByRole("button", { name: "Trefferpunkte ändern" }).click();
    await player.getByLabel("Neue Trefferpunkte").fill("9");
    await player.getByRole("button", { name: "Speichern", exact: true }).click();
    await expect(player.getByRole("status")).toContainText("Trefferpunkte gespeichert.");
    await tab.getByRole("button", { name: "Speichern", exact: true }).click();
    await expect(tab.getByRole("alert")).toContainText("wurden in einem anderen Tab");
    await expect(tab.getByRole("progressbar")).toHaveAttribute("value", "9");

    await player.getByRole("button", { name: "Inventar", exact: true }).click();
    await expect(player.getByText("Wanderstab", { exact: true })).toBeVisible();
    await player.getByRole("button", { name: "Zauber", exact: true }).click();
    await player.getByText("Funkenspur", { exact: true }).click();
    await expect(player.getByText("Eine Spur aus <em>Licht</em>.", { exact: true })).toBeVisible();
    await player.getByRole("button", { name: "Verlauf", exact: true }).click();
    await expect(player.getByText("12 → 9 TP", { exact: true })).toBeVisible();

    await player.getByRole("button", { name: "Aktionen", exact: true }).click();
    await player.getByRole("button", { name: "Würfeln", exact: true }).click();
    await expect(player.getByRole("status").filter({ hasText: "1d20 →" })).toBeVisible();
    await player.getByRole("button", { name: "Zauber", exact: true }).click();
    await player.getByRole("button", { name: "Grad 1: Platz verbrauchen" }).click();
    await expect(player.getByRole("status").filter({ hasText: "2/3 verfügbar" })).toBeVisible();
    await player.getByRole("button", { name: "Inventar", exact: true }).click();
    await player.getByLabel("Katalog durchsuchen").fill("Proviant");
    const [catalog] = await Promise.all([
      player.waitForResponse((response) => response.url().includes("/catalog?q=Proviant"), { timeout: 5000 }),
      player.getByRole("button", { name: "Suchen", exact: true }).click(),
    ]);
    expect(catalog.status()).toBe(200);
    expect(await catalog.json()).toEqual([expect.objectContaining({ name: "Proviant" })]);
    const item = player.getByRole("combobox", { name: "Gegenstand", exact: true });
    await expect(item).toBeVisible();
    await item.selectOption({ label: "Proviant" });
    await player.getByRole("button", { name: "Anfragen", exact: true }).click();
    await expect(player.getByRole("status").filter({ hasText: "Proviant angefragt" })).toBeVisible();
    await page.getByRole("button", { name: "Aktualisieren" }).click();
    await page.getByRole("button", { name: "Freigeben", exact: true }).click();
    await expect(page.getByRole("status")).toContainText("Gegenstand freigegeben.");

    await page.getByRole("link", { name: "Zur Kampagne" }).click();
    await page.getByRole("link", { name: "Journal", exact: true }).click();
    await page.getByRole("button", { name: /Importiertes Thema/ }).click();
    await expect(page.getByText("Erster Eintrag aus der Testquelle")).toBeVisible();
    await player.getByRole("link", { name: `Nebelpfad ${run}` }).click();
    await player.getByRole("link", { name: "Journal", exact: true }).click();
    await expect(player.getByText("Es gibt noch keine sichtbaren Themen.")).toBeVisible();
    await page.getByRole("button", { name: "Mit Kampagne teilen" }).click();
    await expect(page.getByText("Für Kampagnenmitglieder sichtbar")).toBeVisible();
    await player.getByRole("button", { name: "Aktualisieren", exact: true }).click();
    await expect(player.getByText("Erster Eintrag aus der Testquelle")).toBeVisible();

    await page.getByRole("link", { name: `Nebelpfad ${run}` }).click();
    await page.getByRole("link", { name: /Rowan Kieselgrund/ }).click();
    await page.getByRole("button", { name: "Aktionen", exact: true }).click();
    await expect(page.getByText("6 W6 verfügbar", { exact: true })).toBeVisible();
    const dice = page.getByLabel("Trefferwürfel einsetzen");
    await dice.fill("4");
    await page.getByRole("button", { name: "Kurze Rast", exact: true }).click();
    await expect(page.getByText("2 W6 verfügbar", { exact: true })).toBeVisible();
    await expect(dice).toHaveValue("0");
    await dice.fill("2");
    await page.getByRole("button", { name: "Kurze Rast", exact: true }).click();
    await expect(page.getByRole("button", { name: "Kurze Rast ohne Trefferwürfel", exact: true })).toBeVisible();
    await expect(dice).toHaveCount(0);
    expect(errors).toEqual([]);
  } finally {
    await mobile.close();
  }
});
