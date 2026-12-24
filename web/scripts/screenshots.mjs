// Screenshot the deployed demo for the README. Usage: node scripts/screenshots.mjs <base-url>
import { chromium } from "@playwright/test";

const base = process.argv[2].replace(/\/$/, "");
const shots = [
  ["results", "/results/", "Frozen-test results"],
  ["home", "/", null],
  ["pair", "/pair/EURUSD/", null],
  ["track-record", "/track-record/", null],
];
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
for (const [name, path, text] of shots) {
  await page.goto(base + path, { waitUntil: "networkidle" });
  if (text) await page.getByText(text).first().waitFor({ timeout: 20000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `../docs/screenshots/${name}.png`, fullPage: name === "results" });
  console.log("saved", name);
}
await browser.close();
