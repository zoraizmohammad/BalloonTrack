import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("control API", () => {
  it("uses a POST for stop", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ mode: "simulation" }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await api.stop();
    expect(fetchMock).toHaveBeenCalledWith("/api/control/stop", expect.objectContaining({ method: "POST" }));
  });

  it("surfaces backend rejection messages", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Recording already active" }), { status: 409 })));
    await expect(api.startSession()).rejects.toThrow("Recording already active");
  });

  it("sends an explicit replay seek without any hardware operation", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ frame_index: 4, frame_count: 10, paused: true, speed: 1, source_time_s: 2 }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await api.replayControl({ action: "seek", frame_index: 4 });
    expect(fetchMock).toHaveBeenCalledWith("/api/replay/control", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ action: "seek", frame_index: 4 }),
    }));
  });
});
