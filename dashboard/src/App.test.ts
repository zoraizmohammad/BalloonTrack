import { describe, expect, it } from "vitest";
import { configError } from "./App";
import type { DetectorConfig } from "./api";

const valid: DetectorConfig = {
  threshold: 70,
  min_area_px: 100,
  max_area_px: 2000,
  prediction_ms: 80,
};

describe("staged detector configuration", () => {
  it("accepts a bounded profile", () => {
    expect(configError(valid)).toBeNull();
  });

  it("rejects an inverted area range", () => {
    expect(configError({ ...valid, max_area_px: 50 })).toMatch(/Maximum area/);
  });

  it("rejects nonfinite and out-of-range values before applying", () => {
    expect(configError({ ...valid, threshold: Number.NaN })).not.toBeNull();
    expect(configError({ ...valid, prediction_ms: 501 })).not.toBeNull();
  });
});
