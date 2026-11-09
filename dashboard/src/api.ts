export type Mode = "simulation" | "replay" | "hardware";

export interface Target {
  detected: boolean;
  x_px: number;
  y_px: number;
  predicted_x_px: number | null;
  predicted_y_px: number | null;
  uncertainty_px: number;
  track_state?: string;
}

export interface Status {
  mode: Mode;
  running: boolean;
  frame_id: number;
  monotonic_ms: number;
  target: Target | null;
  depth: { valid: boolean; range_m: number | null } | null;
  controller: {
    state: string;
    yaw_deg: number | null;
    pitch_deg: number | null;
    button_pressed: boolean;
    feedback_available: boolean;
  };
  blockers: string[];
  rates: { color_hz: number; depth_hz: number; processed_hz: number };
}

export interface DetectorConfig {
  threshold: number;
  min_area_px: number;
  max_area_px: number;
  prediction_ms: number;
}

export interface Session {
  id: string;
  started_at: string;
  ended_at: string | null;
  frame_count: number;
  mode?: Mode;
}

export interface DatasetFrame {
  frame_id: number;
  time_s: number;
  detected: { x_px?: number; y_px?: number } | null;
  label: { visible: boolean; box: [number, number, number, number] | null } | null;
}

export interface ExperimentSummary {
  labeled_frames: number;
  unlabeled_frames: number;
  positive_frames: number;
  negative_frames: number;
  detection_recall: number | null;
  false_positive_rate: number | null;
  median_localization_error_px: number | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    let reason = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (typeof body.detail === "string") reason = body.detail;
    } catch {
      // The HTTP status still identifies a non-JSON response.
    }
    throw new Error(reason);
  }
  return (await response.json()) as T;
}

export const api = {
  status: () => request<Status>("/api/status"),
  config: () => request<DetectorConfig>("/api/config"),
  updateConfig: (config: DetectorConfig) =>
    request<DetectorConfig>("/api/config", {
      method: "PUT",
      body: JSON.stringify(config),
    }),
  sessions: () => request<Session[]>("/api/sessions"),
  startSession: () => request<Session>("/api/sessions/start", { method: "POST" }),
  stopSession: () => request<Session>("/api/sessions/stop", { method: "POST" }),
  stop: () => request<Status>("/api/control/stop", { method: "POST" }),
  frames: (sessionId: string) => request<DatasetFrame[]>(`/api/datasets/frames?session_id=${encodeURIComponent(sessionId)}`),
  saveLabel: (sessionId: string, frameId: number, visible: boolean, box: [number, number, number, number] | null) =>
    request<DatasetFrame>("/api/datasets/labels", {
      method: "PUT",
      body: JSON.stringify({ session_id: sessionId, frame_id: frameId, visible, box }),
    }),
  summary: (sessionId: string) => request<ExperimentSummary>(`/api/experiments/summary?session_id=${encodeURIComponent(sessionId)}`),
};
