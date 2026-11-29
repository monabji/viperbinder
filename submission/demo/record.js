/* Record the ViperBinder demo. Run from the repository root:
 *
 *   NODE_PATH=~/.local/share/mise/installs/playwright/latest/node_modules \
 *     node submission/demo/record.js
 *
 * Requires a static server on http://localhost:8080 serving the repo root:
 *   python -m http.server 8080
 *
 * Output: submission/demo/raw/*.webm
 */

const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const BASE = process.env.VB_BASE || "http://localhost:8080";
const OUT = path.resolve(__dirname, "raw");
fs.mkdirSync(OUT, { recursive: true });

const wait = (page, ms) => page.waitForTimeout(ms);

async function smoothScroll(page, y, ms = 1200) {
  await page.evaluate(({ y, ms }) => {
    const start = window.scrollY;
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / ms);
      const eased = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      window.scrollTo(0, start + (y - start) * eased);
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }, { y, ms });
  await wait(page, ms + 100);
}

async function rotateViewer(page) {
  const box = await page.locator("#structure-viewer").boundingBox();
  if (!box) return;
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  for (let i = 0; i < 24; i++) {
    await page.mouse.move(cx + i * 7, cy + Math.sin(i / 3) * 22);
    await wait(page, 35);
  }
  await page.mouse.up();
}

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: "/usr/bin/chromium", args: ["--no-sandbox", "--enable-unsafe-swiftshader"] });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    recordVideo: { dir: OUT, size: { width: 1440, height: 900 } },
  });
  const page = await context.newPage();
  page.on("console", (m) => { if (m.type() === "error") console.error("console:", m.text()); });

  await page.goto(`${BASE}/web/`, { waitUntil: "networkidle" });
  await page.waitForSelector("#candidate-rows tr", { timeout: 15000 });
  await wait(page, 5200);

  // 01 — problem: hero, then drift to the ledger (20 s)
  await wait(page, 4500);
  await smoothScroll(page, 640, 5000);
  await wait(page, 6500);
  await smoothScroll(page, 900, 2200);
  await wait(page, 2500);

  // 02 — idea: choose a toxin (12 s)
  await page.locator('.target-option:has(input[value="daboia_pla2"])').click();
  await wait(page, 1800);
  await page.locator("#candidate-rows tr").first().hover();
  await wait(page, 9000);

  // 03 — pipeline: methods view (25 s)
  await page.click('a[data-nav="methods"]');
  await wait(page, 1200);
  await smoothScroll(page, 900, 3500);
  await wait(page, 5200);
  await smoothScroll(page, 1700, 3500);
  await wait(page, 6500);
  await smoothScroll(page, 2400, 2000);
  await wait(page, 9000);

  // 04 — app: candidate detail (22 s)
  await page.goto(`${BASE}/web/#/candidate/VB-001`, { waitUntil: "networkidle" });
  await page.waitForSelector("#structure-viewer canvas", { timeout: 15000 }).catch(() => {});
  await wait(page, 2600);
  await rotateViewer(page);
  await wait(page, 2400);
  await rotateViewer(page);
  await wait(page, 1200);
  await smoothScroll(page, 420, 2600);
  await wait(page, 2400);
  await smoothScroll(page, 760, 2200);
  await wait(page, 2200);
  await page.locator("#add-shortlist").click();
  await wait(page, 6600);

  // 05 — India and cross-reactivity: shortlist (17 s)
  await page.goto(`${BASE}/web/#/shortlist`, { waitUntil: "networkidle" });
  await wait(page, 1800);
  await page.locator("#copy-link").click().catch(() => {});
  await wait(page, 3600);
  await smoothScroll(page, 340, 2200);
  await wait(page, 8200);

  // 06 — caveat: methods limits (17 s)
  await page.goto(`${BASE}/web/#/methods`, { waitUntil: "networkidle" });
  await page.evaluate(() => {
    const el = [...document.querySelectorAll("h2")].find((h) => h.textContent.includes("Limits"));
    if (el) el.scrollIntoView({ block: "start" });
  });
  await wait(page, 1000);
  await smoothScroll(page, await page.evaluate(() => window.scrollY + 260), 2400);
  await wait(page, 10000);

  // 07 — close: back to the hero (17 s)
  await page.goto(`${BASE}/web/#/atlas`, { waitUntil: "networkidle" });
  await wait(page, 1500);
  await smoothScroll(page, 0, 1600);
  await wait(page, 12000);

  const video = page.video();
  await context.close();
  const src = video ? await video.path() : null;
  await browser.close();
  if (src) {
    const dest = path.join(OUT, "viperbinder-demo.webm");
    fs.copyFileSync(src, dest);
    console.log("video:", dest);
  }
})();
