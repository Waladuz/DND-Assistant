import { randomBytes } from "node:crypto";
import { expect, test } from "@playwright/test";

test("shared map synchronizes movement and attacks over WebSocket", async ({ browser, page }) => {
  const run = process.env.VTT_E2E_RUN;
  const password = process.env.VTT_E2E_PASSWORD;
  if (!run || !password) throw new Error("Seed the synthetic browser database before running Playwright.");
  async function image(color: string, width: number, height: number) {
    const png = await page.evaluate(({ color, width, height }) => {
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d")!;
      ctx.fillStyle = color;
      ctx.fillRect(0, 0, width, height);
      return canvas.toDataURL("image/png").split(",")[1]!;
    }, { color, width, height });
    return { name: "probe.png", mimeType: "image/png", buffer: Buffer.from(png, "base64") };
  }
  await page.goto("/");
  await page.getByLabel("Benutzername").fill(`dm-${run}`);
  await page.getByLabel("Passwort").fill(password);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
  await page.getByRole("link", { name: new RegExp(`Nebelpfad ${run}`) }).click();
  await page.getByRole("link", { name: "Kampagne verwalten" }).click();
  await page.getByRole("button", { name: "Einladung erstellen" }).click();
  const invitation = page.getByLabel("Einladungslink");
  await expect(invitation).toBeVisible();
  const playerContext = await browser.newContext({ viewport: { width: 1400, height: 900 } });
  try {
    const player = await playerContext.newPage();
    await player.goto(await invitation.inputValue());
    await player.getByLabel("Anzeigename").fill("Karten-Testspieler");
    await player.getByLabel("Benutzername").fill(`map-${randomBytes(6).toString("hex")}`);
    await player.getByLabel("Passwort").fill(randomBytes(24).toString("hex"));
    await player.getByRole("button", { name: "Einladung annehmen" }).click();
    await expect(player.getByText("Die Spielleitung hat dir noch keinen Charakter freigegeben.")).toBeVisible();
    await page.getByRole("button", { name: "Aktualisieren" }).click();
    const grant = page.getByRole("group", { name: /Karten-Testspieler/ }).getByRole("checkbox", { name: "Ilyra Mooswacht" });
    await grant.click();
    await expect(grant).toBeChecked();
    await page.getByRole("link", { name: "Zur Kampagne" }).click();
    await page.getByRole("link", { name: "Battle Maps", exact: true }).click();
    await page.getByRole("button", { name: "Karte anlegen", exact: true }).click();
    await page.getByLabel("Kartenname").fill("Kartenprobe");
    await page.getByLabel("Kartenbild").setInputFiles(await image("#39443a", 320, 240));
    await page.getByRole("button", { name: "Karte hochladen" }).click();
    await expect(page.getByRole("heading", { name: "Kartenprobe" })).toBeVisible();
    const fogTools = page.getByRole("region", { name: "Fog of War" });
    const revealRadius = fogTools.getByRole("combobox", { name: "Sicht beim Bewegen", exact: true });
    await expect(fogTools.getByRole("button", { name: "Nebel aktivieren" })).toBeVisible();
    await expect(revealRadius).toHaveValue("2");
    await expect(page.getByText("Live verbunden", { exact: true })).toBeVisible();
    await page.getByRole("combobox", { name: "Charakter", exact: true }).selectOption({ label: "Ilyra Mooswacht" });
    await page.getByRole("button", { name: "Token platzieren" }).click();
    await page.getByLabel("Token auswählen").selectOption({ label: "Ilyra Mooswacht" });
    await expect(page.getByLabel("Position X", { exact: true })).toHaveValue("20");
    await page.getByLabel("Tokenbild").setInputFiles(await image("#ff00ff", 96, 128));
    await page.getByRole("button", { name: "Bild speichern" }).click();
    await expect(page.getByRole("button", { name: "Bild ersetzen" })).toBeVisible();
    await page.getByRole("combobox", { name: "Typ", exact: true }).selectOption("monster");
    await page.getByRole("combobox", { name: "Monster", exact: true }).selectOption({ label: "Moorläufer" });
    await page.getByRole("button", { name: "Token platzieren" }).click();
    const picker = page.getByLabel("Token auswählen");
    await expect(picker.locator("option")).toHaveCount(3);
    await picker.selectOption({ label: "Moorläufer" });
    await page.getByLabel("Tokenbild").setInputFiles(await image("#00ff00", 96, 128));
    await page.getByRole("button", { name: "Bild speichern" }).click();
    await expect(page.getByRole("button", { name: "Bild ersetzen" })).toBeVisible();
    await page.getByLabel("Trefferpunkte", { exact: true }).fill("1");
    await page.getByRole("button", { name: "TP speichern" }).click();
    await expect(page.getByText(/^1 \/ \d+ TP$/)).toBeVisible();
    await picker.selectOption({ label: "Ilyra Mooswacht" });
    await page.getByRole("button", { name: "Angriff starten" }).click();
    await page.getByLabel("Angriffsziel").selectOption({ label: "Moorläufer" });
    const weaponPreview = page.getByRole("dialog", { name: "Angriff auf Moorläufer" });
    await expect(weaponPreview.getByRole("radio", { name: /Wanderstab.*1d6-1/ })).toBeVisible();
    await expect(weaponPreview.getByRole("radio", { name: /Funkenspur/ })).toBeVisible();
    await weaponPreview.getByRole("button", { name: "Angriffsfenster schließen" }).click();
    await page.getByText("Angriffe für Ilyra Mooswacht", { exact: true }).click();
    await page.getByRole("button", { name: "Angriff hinzufügen" }).click();
    await page.getByLabel("Waffe aus Inventar").selectOption({ label: "Wanderstab" });
    await expect(page.getByLabel("Angriffsname")).toHaveValue("Wanderstab");
    await page.getByLabel("Angriffsbonus").fill("99");
    await page.getByLabel("Reichweite in Feldern").fill("3");
    await page.getByLabel("Schaden", { exact: false }).fill("1d4+2");
    await page.getByRole("button", { name: "Angriff speichern" }).click();
    await expect(page.getByRole("button", { name: "Angriff hinzufügen" })).toBeVisible();

    await player.reload();
    await player.getByRole("link", { name: /Ilyra Mooswacht/ }).click();
    await expect(player.getByRole("heading", { name: "Ilyra Mooswacht", exact: true })).toBeVisible();
    await player.getByRole("link", { name: "Battle Maps", exact: true }).click();
    await expect(player.getByText("Die Spielleitung hat noch keine Battle Map freigegeben.")).toBeVisible();
    await page.getByRole("button", { name: "Karte freigeben" }).click();
    await expect(page.getByRole("button", { name: "Freigabe aufheben" })).toBeVisible();
    await player.getByRole("button", { name: "Aktualisieren", exact: true }).click();
    await player.getByRole("link", { name: "Kartenprobe", exact: true }).click();
    await expect(player.getByText("Live verbunden", { exact: true })).toBeVisible();
    await expect(player.getByText("Nebel aus", { exact: true })).toBeVisible();

    await player.getByLabel("Token auswählen").selectOption({ label: "Moorläufer" });
    await expect(player.getByRole("button", { name: "Token bewegen" })).toHaveCount(0);
    await expect(player.getByRole("button", { name: "Angriff starten" })).toHaveCount(0);
    await player.getByLabel("Token auswählen").selectOption({ label: "Ilyra Mooswacht" });
    await expect(player.getByRole("button", { name: "Token bewegen" })).toBeVisible();
    const canvas = player.getByRole("img", { name: "Interaktive Karte Kartenprobe" });
    await expect(canvas).toBeVisible();
    await player.getByRole("button", { name: "Ganze Karte anzeigen" }).click();
    const box = (await canvas.boundingBox())!;
    const scale = Math.min((box.width - 32) / 320, (box.height - 32) / 240);
    const left = box.x + (box.width - 320 * scale) / 2;
    const top = box.y + (box.height - 240 * scale) / 2;
    async function pixelsAt(points: [number, number][]) {
      const screenshot = (await canvas.screenshot({ scale: "css" })).toString("base64");
      const positions = points.map(([x, y]) => [Math.round(left - box.x + x * scale), Math.round(top - box.y + y * scale)]);
      return player.evaluate(async ({ screenshot, positions }) => {
        const data = Uint8Array.from(atob(screenshot), (character) => character.charCodeAt(0));
        const bitmap = await createImageBitmap(new Blob([data], { type: "image/png" }));
        const pixels = new OffscreenCanvas(bitmap.width, bitmap.height).getContext("2d")!;
        pixels.drawImage(bitmap, 0, 0);
        bitmap.close();
        return positions.map(([x, y]) => Array.from(pixels.getImageData(x!, y!, 1, 1).data.slice(0, 3)));
      }, { screenshot, positions });
    }
    await expect.poll(async () => {
      const [[heroRed, heroGreen, heroBlue], [monsterRed, monsterGreen, monsterBlue]] =
        await pixelsAt([[20, 20], [60, 20]]);
      return heroRed! > 235 && heroGreen! < 20 && heroBlue! > 235
        && monsterRed! < 20 && monsterGreen! > 235 && monsterBlue! < 20;
    }).toBe(true);
    await player.mouse.move(left + 20 * scale, top + 20 * scale);
    await player.mouse.down();
    await player.mouse.move(left + 100 * scale, top + 100 * scale, { steps: 8 });
    await player.mouse.up();
    await expect(page.getByLabel("Position X", { exact: true })).toHaveValue("100");
    await expect(page.getByLabel("Position Y", { exact: true })).toHaveValue("100");

    await page.getByLabel("Token auswählen").selectOption({ label: "Moorläufer" });
    const dialog = player.getByRole("dialog", { name: "Angriff auf Moorläufer" });
    // The test uses a high attack bonus. A natural 1 still misses, so allow a fresh attempt.
    for (let attempt = 0; attempt < 6; attempt++) {
      await player.getByRole("button", { name: "Angriff starten" }).click();
      if (attempt === 0) {
        await player.mouse.click(left + 60 * scale, top + 20 * scale);
      } else {
        await player.getByLabel("Angriffsziel").selectOption({ label: "Moorläufer" });
      }
      await expect(dialog).toBeVisible();
      await expect(dialog.getByRole("radio", { name: /Waffenloser Schlag/ })).toBeDisabled();
      await dialog.getByRole("radio", { name: /Wanderstab/ }).check();
      await dialog.getByLabel("Zusatzschaden (optional)").fill("2");
      await dialog.getByRole("button", { name: "Angriff würfeln" }).click();
      await expect(dialog.getByText("Trefferwurf", { exact: true })).toBeVisible();
      const missed = await dialog.getByRole("heading", { name: "Fehlschlag", exact: true }).isVisible();
      if (!missed) break;
      await dialog.getByRole("button", { name: "Schließen", exact: true }).click();
    }
    await expect(dialog.getByText("Moorläufer hat 0 TP.")).toBeVisible();
    await expect(dialog.getByText("Zusatzschaden", { exact: true })).toBeVisible();
    await expect(page.getByText("0 TP · außer Gefecht", { exact: true })).toBeVisible();
    await dialog.getByRole("button", { name: "Schließen", exact: true }).click();

    await page.getByLabel("Trefferpunkte", { exact: true }).fill("2");
    await page.getByRole("button", { name: "TP speichern" }).click();
    await expect(page.getByText(/^2 \/ \d+ TP$/)).toBeVisible();
    await picker.selectOption({ label: "Ilyra Mooswacht" });
    await page.getByRole("button", { name: "Angriff starten" }).click();
    await page.getByLabel("Angriffsziel").selectOption({ label: "Moorläufer" });
    const dmAttack = page.getByRole("dialog", { name: "Angriff auf Moorläufer" });
    await dmAttack.getByRole("radio", { name: /Freier Angriff/ }).check();
    await dmAttack.getByRole("combobox", { name: "Auswertung", exact: true }).selectOption("direct");
    await dmAttack.getByLabel("Manueller Schaden").fill("2");
    await dmAttack.getByRole("button", { name: "Schaden anwenden" }).click();
    await expect(dmAttack.getByRole("heading", { name: "Schaden erfasst" })).toBeVisible();
    await expect(dmAttack.getByText("Moorläufer hat 0 TP.")).toBeVisible();
    await dmAttack.getByRole("button", { name: "Schließen", exact: true }).click();

    const visibleEnemy = player.getByRole("option", { name: "Moorläufer", exact: true });
    await expect(player.getByRole("region", { name: "Fog of War" })).toHaveCount(0);
    await fogTools.getByRole("button", { name: "Nebel aktivieren" }).click();
    await expect(player.getByText("Nebel aktiv", { exact: true })).toBeVisible();
    await expect(visibleEnemy).toHaveCount(0);
    await expect(picker.locator("option", { hasText: "Moorläufer" })).toHaveCount(1);
    await expect.poll(() => pixelsAt([[105, 20]])).toEqual([[18, 23, 29]]);

    await page.getByRole("button", { name: "Ganze Karte anzeigen" }).click();
    const dmCanvas = page.getByRole("img", { name: "Interaktive Karte Kartenprobe" });
    const dmBox = (await dmCanvas.boundingBox())!;
    const dmScale = Math.min((dmBox.width - 32) / 320, (dmBox.height - 32) / 240);
    const dmLeft = dmBox.x + (dmBox.width - 320 * dmScale) / 2;
    const dmTop = dmBox.y + (dmBox.height - 240 * dmScale) / 2;
    await fogTools.getByRole("button", { name: "Aufdecken", exact: true }).click();
    await page.mouse.move(dmLeft + 45 * dmScale, dmTop + 10 * dmScale);
    await page.mouse.down();
    await page.mouse.move(dmLeft + 105 * dmScale, dmTop + 105 * dmScale, { steps: 6 });
    await page.mouse.up();
    await expect(visibleEnemy).toHaveCount(1);
    await expect.poll(async () => (await pixelsAt([[105, 20]]))[0][1]).toBeGreaterThan(50);

    await fogTools.getByRole("button", { name: "Verhüllen", exact: true }).click();
    await page.mouse.click(dmLeft + 60 * dmScale, dmTop + 20 * dmScale);
    await expect(visibleEnemy).toHaveCount(0);

    await expect(revealRadius).toHaveValue("2");
    await revealRadius.selectOption("1");
    await expect(revealRadius).toHaveValue("1");
    await fogTools.getByRole("button", { name: "Alles verhüllen" }).click();
    await expect.poll(() => pixelsAt([[105, 20]])).toEqual([[18, 23, 29]]);
    await player.mouse.move(left + 100 * scale, top + 100 * scale);
    await player.mouse.down();
    await player.mouse.move(left + 100 * scale, top + 60 * scale, { steps: 6 });
    await player.mouse.up();
    await expect(visibleEnemy).toHaveCount(1);
    await expect(page.getByLabel("Position Y", { exact: true })).toHaveValue("60");
    await expect.poll(async () => (await pixelsAt([[105, 20]]))[0][1]).toBeGreaterThan(50);

    await player.reload();
    await expect(player.getByText("Live verbunden", { exact: true })).toBeVisible();
    await expect(visibleEnemy).toHaveCount(1);
    await player.getByLabel("Token auswählen").selectOption({ label: "Ilyra Mooswacht" });
    await expect(player.getByLabel("Position X", { exact: true })).toHaveValue("100");

    const dmInitiative = page.getByRole("region", { name: "Initiative", exact: true });
    const playerInitiative = player.getByRole("region", { name: "Initiative", exact: true });
    await dmInitiative.getByRole("button", { name: "Kampf vorbereiten" }).click();
    await playerInitiative.getByLabel("Eigenes W20-Ergebnis").fill("17");
    await playerInitiative.getByRole("button", { name: "Übernehmen", exact: true }).click();
    await expect(playerInitiative.getByRole("button", { name: "Initiative würfeln" })).toHaveCount(0);
    await expect(dmInitiative.getByRole("listitem").filter({ hasText: "Ilyra Mooswacht" })
      .locator(".map-initiative-value")).not.toHaveText("–");
    await dmInitiative.getByRole("button", { name: "Kampf starten" }).click();
    await expect(playerInitiative.getByText("Runde 1", { exact: true })).toBeVisible();
    const dmOrder = dmInitiative.getByRole("list", { name: "Initiativereihenfolge" });
    const playerOrder = playerInitiative.getByRole("list", { name: "Initiativereihenfolge" });
    const scores = (await dmOrder.locator(".map-initiative-value").allTextContents()).map(Number);
    expect(scores).toHaveLength(2);
    expect(scores.every(Number.isFinite)).toBe(true);
    expect(scores).toEqual([...scores].sort((a, b) => b - a));
    const first = dmOrder.getByRole("listitem").first();
    const second = dmOrder.getByRole("listitem").nth(1);
    await expect(first).toHaveAttribute("aria-current", "true");
    await dmInitiative.getByRole("button", { name: "Nächster Zug" }).click();
    await expect(second).toHaveAttribute("aria-current", "true");
    await expect(playerOrder.getByRole("listitem").nth(1)).toHaveAttribute("aria-current", "true");
    await dmInitiative.getByRole("button", { name: "Kampf beenden" }).click();
    await dmInitiative.getByRole("button", { name: "Ende bestätigen" }).click();
    await expect(playerInitiative.getByText("Beendet", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: "Freigabe aufheben" }).click();
    await expect(player.getByRole("alert")).toContainText("nicht verfügbar");
    await expect(canvas).toHaveCount(0);
  } finally { await playerContext.close(); }
});
