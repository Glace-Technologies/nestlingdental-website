import { chromium } from "playwright";
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
for (const [route, out] of [["/blog/", "/tmp/local-blog-index.png"], ["/blog/10-signs-you-should-visit-a-dentist-immediately-dont-ignore-these-dental-warning-signs/", "/tmp/local-blog-post.png"]]) {
  const p = await ctx.newPage();
  await p.goto("http://127.0.0.1:8808" + route, { waitUntil: "load" });
  await p.waitForTimeout(1000);
  await p.screenshot({ path: out, fullPage: true });
  await p.close();
}
console.log("shots taken");
await b.close();
