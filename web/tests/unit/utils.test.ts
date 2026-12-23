import { describe, it, expect } from "vitest";
import fs from "fs";
import path from "path";
import { formatPrice, pipSize, formatTime } from "../../src/lib/utils";

describe("web utilities", () => {
  it("formats JPY and non-JPY prices and pip sizes", () => {
    expect(formatPrice("EURUSD", 1.085)).toBe("1.08500");
    expect(formatPrice("USDJPY", 150.1234)).toBe("150.123");
    expect(pipSize("EURUSD")).toBe(0.0001);
    expect(pipSize("USDJPY")).toBe(0.01);
  });

  it("formats UTC timestamps deterministically", () => {
    expect(formatTime("2025-12-31T14:30:00Z", false)).toBe("14:30 UTC");
  });

  it("validates E1/E4/E5/E7 fields in generated mock JSON", () => {
    const mockPath = path.resolve(__dirname, "../../public/mock/forecast_latest_h60.json");
    const data = JSON.parse(fs.readFileSync(mockPath, "utf-8"));
    expect(data.pairs.length).toBe(6);
    for (const p of data.pairs) {
      expect(typeof p.range90_path_up_pips).toBe("number");
      expect(typeof p.range90_path_dn_pips).toBe("number");
      expect(typeof p.atr_range_pips).toBe("number");
      expect(typeof p.pip_value_usd_per_lot).toBe("number");
      expect(typeof p.size_pct_of_normal).toBe("number");
      expect(Array.isArray(p.touch_probs)).toBe(true);
      expect(typeof p.touch_probs[0].p_up).toBe("number");
      expect(typeof p.touch_probs[0].p_dn).toBe("number");
      expect(typeof p.touch_probs[0].p_either).toBe("number");
    }
  });
});
