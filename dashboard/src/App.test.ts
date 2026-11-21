import { describe, expect, it } from "vitest";
import { configError, formatRange } from "./App";
import type { DetectorConfig } from "./api";

const valid: DetectorConfig = {
  threshold: 70,
  min_area_px: 100,
  max_area_px: 2000,
  prediction_ms: 80,
  score_threshold: 0.5,
  min_visual_size_px: 12,
  track_expiry_ms: 500,
  roi: null,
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

  it("validates camera score and ROI only for camera tuning", () => {
    expect(configError({ ...valid, score_threshold: 0 }, true)).toMatch(/Balloon score/);
    expect(configError({ ...valid, roi: [0.8, 0, 0.3, 1] }, true)).toMatch(/ROI/);
  });
});

describe("camera-only range", () => {
  it("does not render a missing range as zero metres", () => {
    expect(formatRange({ depth: { valid: false, range_m: null } } as Parameters<typeof formatRange>[0])).toBe("Unavailable");
    expect(formatRange({ depth: { valid: true, range_m: null } } as Parameters<typeof formatRange>[0])).toBe("Unavailable");
    expect(formatRange({ mode: "camera", depth: { valid: true, range_m: 2 } } as Parameters<typeof formatRange>[0])).toBe("Unavailable");
  });
});
