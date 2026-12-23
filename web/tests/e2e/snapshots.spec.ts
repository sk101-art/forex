import { test, expect } from "@playwright/test";
import fs from "fs";
import path from "path";

const VIEWPORTS = [
  { name: "mobile-375", width: 375, height: 812 },
  { name: "tablet-768", width: 768, height: 1024 },
  { name: "laptop-1280", width: 1280, height: 800 },
  { name: "desktop-1920", width: 1920, height: 1080 },
];

const THEMES = ["dark", "light"] as const;
const PAGES = [
  { name: "home", path: "/" },
  { name: "pair-eurusd", path: "/pair/EURUSD" },
];

const OUT_DIR = path.resolve(__dirname, "../../../results/screenshots");

for (const vp of VIEWPORTS) {
  for (const theme of THEMES) {
    for (const pg of PAGES) {
      test(`snapshot ${pg.name} ${vp.name} ${theme}`, async ({ page }) => {
        fs.mkdirSync(OUT_DIR, { recursive: true });
        await page.setViewportSize({ width: vp.width, height: vp.height });
        await page.goto(pg.path, { waitUntil: "networkidle" });
        await page.evaluate((t) => {
          document.documentElement.classList.remove("dark", "light");
          document.documentElement.classList.add(t);
        }, theme);
        await page.waitForTimeout(300);
        const file = path.join(OUT_DIR, `${pg.name}_${vp.name}_${theme}.png`);
        await page.screenshot({ path: file, fullPage: true });
        expect(fs.existsSync(file)).toBe(true);
      });
    }
  }
}
