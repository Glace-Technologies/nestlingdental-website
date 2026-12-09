import { chromium } from "playwright";
import { readFileSync, writeFileSync } from "node:fs";
const OUT = process.env.HOME + "/Documents/nestling-site-migration/snapshots";
const names = readFileSync("missing.txt","utf8").trim().split("\n").filter(Boolean);
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
for (const name of names) {
  const route = name === "home" ? "/" : "/" + name.replace(/__/g, "/");
  try {
    const page = await ctx.newPage();
    await page.goto("https://nestlingdental.com" + route, { waitUntil: "domcontentloaded", timeout: 60000 });
    await page.waitForTimeout(6000);
    writeFileSync(`${OUT}/html/${name}.html`, await page.content());
    await page.screenshot({ path: `${OUT}/png/${name}.png`, fullPage: true });
    console.log("OK", name);
    await page.close();
  } catch (e) { console.log("FAIL", name, String(e).slice(0,100)); }
}
await browser.close();
