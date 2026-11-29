/* Capture one structure image per candidate for the printable report. */
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "../..");
const BASE = process.env.VB_BASE || "http://localhost:8080/web/";

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: "/usr/bin/chromium",
    args: ["--no-sandbox", "--enable-unsafe-swiftshader", "--use-gl=swiftshader"] });
  const ctx = await browser.newContext({ viewport: { width: 1000, height: 900 } });
  const page = await ctx.newPage();
  const data = JSON.parse(fs.readFileSync(path.join(ROOT, "data/candidates.json"), "utf8"));
  for (const c of data.candidates) {
    await page.goto(`${BASE}#/candidate/${c.id}`, { waitUntil: "networkidle" });
    await page.waitForSelector("#structure-viewer canvas", { timeout: 15000 }).catch(() => {});
    await page.waitForTimeout(1500);
    const el = page.locator("#structure-viewer");
    await el.screenshot({ path: path.join(ROOT, `structures/candidates/${c.id}.png`) });
    console.log(c.id);
  }
  await browser.close();
})();
