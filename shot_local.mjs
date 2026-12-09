import { chromium } from "playwright";
const b = await chromium.launch();
const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
await p.goto("http://127.0.0.1:8077/", { waitUntil: "load", timeout: 30000 });
await p.waitForTimeout(1500);
await p.screenshot({ path: "/tmp/local-home.png", fullPage: true });
console.log("shot taken");
await b.close();
