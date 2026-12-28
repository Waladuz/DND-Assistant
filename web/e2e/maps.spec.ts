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
    await expect.poll(async () => {
      const screenshot = (await canvas.screenshot({ scale: "css" })).toString("base64");
      return player.evaluate(async ({ screenshot, heroX, monsterX, y }) => {
        const data = Uint8Array.from(atob(screenshot), (character) => character.charCodeAt(0));
        const bitmap = await createImageBitmap(new Blob([data], { type: "image/png" }));
        const pixels = new OffscreenCanvas(bitmap.width, bitmap.height).getContext("2d")!;
        pixels.drawImage(bitmap, 0, 0);
        bitmap.close();
        const [heroRed, heroGreen, heroBlue] = pixels.getImageData(heroX, y, 1, 1).data;
        const [monsterRed, monsterGreen, monsterBlue] = pixels.getImageData(monsterX, y, 1, 1).data;
        return heroRed > 235 && heroGreen < 20 && heroBlue > 235
          && monsterRed < 20 && monsterGreen > 235 && monsterBlue < 20;
      }, { screenshot, heroX: Math.round(left - box.x + 20 * scale), monsterX: Math.round(left - box.x + 60 * scale),
        y: Math.round(top - box.y + 20 * scale) });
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

    await player.reload();
    await expect(player.getByText("Live verbunden", { exact: true })).toBeVisible();
    await player.getByLabel("Token auswählen").selectOption({ label: "Ilyra Mooswacht" });
    await expect(player.getByLabel("Position X", { exact: true })).toHaveValue("100");
    await page.getByRole("button", { name: "Freigabe aufheben" }).click();
    await expect(player.getByRole("alert")).toContainText("nicht verfügbar");
    await expect(canvas).toHaveCount(0);
  } finally { await playerContext.close(); }
});
