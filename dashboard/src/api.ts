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
    simulated_action_count?: number;
    protocol_session?: number | null;
    protocol_rejected_frames?: number | null;
  };
  blockers: string[];
  rates: { color_hz: number; depth_hz: number; processed_hz: number };
}

export interface DetectorConfig {
  schema_version?: 1;
  threshold: number;
  min_area_px: number;
  max_area_px: number;
  prediction_ms: number;
}

export interface ConfigRevision {
  revision: number;
  created_at: string;
  config: DetectorConfig;
}

export interface BaselineComparison {
  source: string;
  frame_count: number;
  labeled_visible_frames: number;
  prediction_horizon_ms: number;
  maximum_label_skew_ms: number;
  latest: ErrorSummary;
  filtered: ErrorSummary;
  predicted: ErrorSummary;
}

interface ErrorSummary {
  count: number;
  median_error_px: number | null;
  p95_error_px: number | null;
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

export interface ReplayStatus {
  frame_index: number;
  frame_count: number;
  paused: boolean;
  speed: number;
  source_time_s: number;
}

export type ReplayAction =
  | { action: "play" | "pause" }
  | { action: "seek"; frame_index: number }
  | { action: "speed"; speed: number };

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
  configHistory: () => request<ConfigRevision[]>("/api/config/history"),
  rollbackConfig: () => request<DetectorConfig>("/api/config/rollback", { method: "POST" }),
  simulatedButton: (pressed: boolean) => request<{ accepted_simulated_action: boolean; state: string; simulated_action_count: number }>("/api/simulation/button", { method: "POST", body: JSON.stringify({ pressed }) }),
  simulatedTrack: () => request<Status>("/api/simulation/track", { method: "POST" }),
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
  compare: (sessionId: string) => request<BaselineComparison>(`/api/experiments/compare?session_id=${encodeURIComponent(sessionId)}`),
  replayStatus: () => request<ReplayStatus>("/api/replay/status"),
  replayControl: (control: ReplayAction) => request<ReplayStatus>("/api/replay/control", { method: "POST", body: JSON.stringify(control) }),
};
