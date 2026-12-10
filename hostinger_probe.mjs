// Log into Hostinger hPanel (creds via env), report what we land on.
// Persistent profile so a verified device stays verified for the whole migration.
import { chromium } from "playwright";

const email = process.env.HP_EMAIL;
const pass = process.env.HP_PASS;
if (!email || !pass) { console.error("missing HP_EMAIL/HP_PASS"); process.exit(2); }

const ctx = await chromium.launchPersistentContext(
  process.env.HOME + "/.glace-hostinger-profile",
  { viewport: { width: 1440, height: 900 }, headless: false, channel: "chrome" },
);
const p = ctx.pages()[0] ?? (await ctx.newPage());
await p.goto("https://hpanel.hostinger.com/", { waitUntil: "domcontentloaded", timeout: 60000 });
await p.waitForTimeout(12000);

const url1 = p.url();
if (url1.includes("login") || (await p.locator('input[type="email"], input[name="email"]').count())) {
  const em = p.locator('input[type="email"], input[name="email"]').first();
  await em.fill(email);
  const pw = p.locator('input[type="password"]').first();
  await pw.fill(pass);
  await p.screenshot({ path: "/tmp/hostinger-1-filled.png" });
  const btn = p.locator('button[type="submit"], button:has-text("Log in"), button:has-text("Login")').first();
  await btn.click();
  await p.waitForTimeout(15000);
}
await p.screenshot({ path: "/tmp/hostinger-2-after.png", fullPage: false });
const body = (await p.textContent("body").catch(() => "")) ?? "";
const flags = {
  url: p.url(),
  title: await p.title(),
  otp: /verification code|verify it.?s you|enter the code|security code/i.test(body),
  captcha: /captcha|not a robot/i.test(body),
  wrongpass: /incorrect|wrong password|try again/i.test(body),
  dashboard: /websites|hosting|domains/i.test(body) && !p.url().includes("login"),
};
console.log(JSON.stringify(flags, null, 1));
await ctx.close();
