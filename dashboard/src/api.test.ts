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
});
