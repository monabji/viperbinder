/* Capture the review screenshots. Serve the repo root on :8080 first.
 * NODE_PATH=~/.local/share/mise/installs/playwright/latest/node_modules \
 *   node docs/screenshots/capture.js
 */
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.env.VB_BASE || "http://localhost:8080/web/";
const OUT = __dirname;

(async () => {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "/usr/bin/chromium",
    args: ["--no-sandbox", "--enable-unsafe-swiftshader", "--use-gl=swiftshader"],
  });

  const shot = async (name, url, width, height, fullPage = true) => {
    const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    await page.goto(url, { waitUntil: "networkidle" });
    await page.waitForTimeout(2500);
    await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage });
    await ctx.close();
    console.log(name);
  };

  await shot("atlas-desktop", BASE, 1440, 1100);
  await shot("atlas-mobile", BASE, 390, 900);
  await shot("detail-desktop", `${BASE}#/candidate/VB-001`, 1440, 1100);
  await shot("detail-mobile", `${BASE}#/candidate/VB-001`, 390, 900);
  await shot("methods-desktop", `${BASE}#/methods`, 1440, 1100);
  await shot("shortlist-desktop", `${BASE}#/shortlist?ids=VB-001,VB-002,VB-003`, 1440, 1100);
  await shot("data-desktop", `${BASE}#/data`, 1440, 1000);
  await browser.close();
})();
