// Reuse the verified profile: look at Websites + plan details, gently.
import { chromium } from "playwright";

const ctx = await chromium.launchPersistentContext(
  process.env.HOME + "/.glace-hostinger-profile",
  { viewport: { width: 1440, height: 900 }, headless: false, channel: "chrome" },
);
const p = ctx.pages()[0] ?? (await ctx.newPage());
await p.goto("https://hpanel.hostinger.com/websites", { waitUntil: "domcontentloaded", timeout: 60000 });
await p.waitForTimeout(10000);
await p.screenshot({ path: "/tmp/hostinger-3-websites.png", fullPage: true });
await p.goto("https://hpanel.hostinger.com/subscriptions", { waitUntil: "domcontentloaded", timeout: 60000 }).catch(() => {});
await p.waitForTimeout(8000);
await p.screenshot({ path: "/tmp/hostinger-4-subscriptions.png", fullPage: true });
console.log("done:", p.url());
await ctx.close();
