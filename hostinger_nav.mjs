// One patient session: wait out the challenge once, then navigate by clicking
// the sidebar (SPA routes, no fresh page loads, no re-challenges).
import { chromium } from "playwright";

const ctx = await chromium.launchPersistentContext(
  process.env.HOME + "/.glace-hostinger-profile",
  { viewport: { width: 1440, height: 900 }, headless: false, channel: "chrome" },
);
const p = ctx.pages()[0] ?? (await ctx.newPage());
await p.goto("https://hpanel.hostinger.com/", { waitUntil: "domcontentloaded", timeout: 60000 });

// outlast the interstitial: the sidebar's Websites entry is the "we're in" signal
await p.locator('text=Websites').first().waitFor({ timeout: 90000 });
await p.waitForTimeout(3000);

await p.locator('a:has-text("Websites"), [role="link"]:has-text("Websites")').first().click();
await p.waitForTimeout(8000);
await p.screenshot({ path: "/tmp/hostinger-5-websites.png", fullPage: true });
const body = (await p.textContent("body").catch(() => "")) ?? "";
const interesting = body.match(/premium[^.\n]{0,40}|business[^.\n]{0,40}|add website|nestling[^\s]*|\.com|\.in\b/gi);
console.log(JSON.stringify({ url: p.url(), hits: [...new Set(interesting || [])].slice(0, 20) }, null, 1));
await ctx.close();
