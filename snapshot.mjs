// Snapshot every route of the live SPA: rendered HTML + full-page PNG + asset URLs.
import { chromium } from "playwright";
import { readFileSync, writeFileSync, readdirSync } from "node:fs";

const BASE = "https://nestlingdental.com";
const OUT = process.env.HOME + "/Documents/nestling-site-migration/snapshots";
const EXPORT = process.env.HOME + "/Documents/nestling-site-migration/export";

const pageSlugs = readdirSync(EXPORT + "/pages").map(f => "/page/" + f.replace(".json", ""));
const blogIndex = JSON.parse(readFileSync(EXPORT + "/blog/index.json", "utf8"));
const blogSlugs = (blogIndex.posts || []).map(p => "/blog/" + String(p.url || p.slug || "").replace(/\/$/, "").split("/").pop());
const routes = ["/", "/about", "/gallery", "/appointment", "/blog", ...blogSlugs, ...pageSlugs];

const assets = new Set();
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
ctx.on("response", r => { const u = r.url(); if (/\.(css|js|png|jpe?g|webp|svg|gif|woff2?|ttf|ico)(\?|$)/i.test(u)) assets.add(u); });

let done = 0, failed = [];
for (const route of routes) {
  const name = route === "/" ? "home" : route.replace(/^\//, "").replace(/\//g, "__");
  try {
    const page = await ctx.newPage();
    await page.goto(BASE + route, { waitUntil: "networkidle", timeout: 45000 });
    await page.waitForTimeout(1200);
    writeFileSync(`${OUT}/html/${name}.html`, await page.content());
    await page.screenshot({ path: `${OUT}/png/${name}.png`, fullPage: true });
    await page.close();
    done++;
  } catch (e) { failed.push(route + " :: " + String(e).slice(0, 80)); }
}
writeFileSync(`${OUT}/network-assets.json`, JSON.stringify([...assets].sort(), null, 1));
console.log(`routes done: ${done}/${routes.length}, assets seen: ${assets.size}`);
if (failed.length) console.log("FAILED:\n" + failed.join("\n"));
await browser.close();
