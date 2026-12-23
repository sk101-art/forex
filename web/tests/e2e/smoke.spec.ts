import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const ROUTES = ["/", "/pair/EURUSD", "/track-record", "/best-time", "/alerts", "/methodology"];

for (const route of ROUTES) {
  test(`route ${route} renders without console/hydration errors and passes axe`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });

    await page.goto(route, { waitUntil: "networkidle" });
    await expect(page.locator("h1").first()).toBeVisible();
    expect(errors).toEqual([]);

    const axe = await new AxeBuilder({ page }).analyze();
    const serious = axe.violations.filter((v) => v.impact === "critical" || v.impact === "serious");
    expect(serious).toEqual([]);
  });
}
