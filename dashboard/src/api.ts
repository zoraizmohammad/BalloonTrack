export type Mode = "simulation" | "replay" | "camera" | "hardware";

export interface Target {
  detected: boolean;
  x_px: number | null;
  y_px: number | null;
  predicted_x_px: number | null;
  predicted_y_px: number | null;
  uncertainty_px: number;
  track_state?: string;
  track_id?: number | null;
  box_xywh?: [number, number, number, number] | null;
  score?: number | null;
}

export interface Status {
  mode: Mode;
  running: boolean;
  frame_id: number;
  monotonic_ms: number;
  target: Target | null;
  detections?: { box_xywh: [number, number, number, number]; score: number; track_id: number | null; selected: boolean }[];
  tracks?: { track_id: number; state: string; x_px: number; y_px: number }[];
  selection_changed?: boolean;
  visual_state?: string;
  camera?: { health: string; error?: string | null; source: string | null; backend: string | null; width_px: number | null; height_px: number | null; frame_width_px?: number | null; frame_height_px?: number | null; reported_fps: number | null; requested_fps: number | null; dropped_reads: number; overwritten_frames: number; requested_properties?: Record<string, number>; reported_properties?: Record<string, number> | null; property_set_results?: Record<string, boolean> | null };
  detector?: { health: string; error?: string | null; backend?: string; input_size_px?: number; class_names?: string[]; weights_sha256?: string; license?: string; source?: string };
  receipt_age_ms?: number | null;
  result_age_ms?: number | null;
  processing_latency_ms?: number | null;
  preview_processing_hz?: number;
  receipt_timestamp_kind?: string;
  depth: { valid: boolean; range_m: number | null; source?: string } | null;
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
  score_threshold: number;
  min_visual_size_px: number;
  track_expiry_ms: number;
  roi: [number, number, number, number] | null;
}

export interface ConfigRevision {
  revision: number;
  created_at: string;
  config: DetectorConfig;
}

export interface CalibrationSummary {
  profile_id: string;
  imported_at: string;
  active: boolean;
}

export interface CalibrationProfile {
  profile_id: string;
  schema_version: number;
  color: { device_id: string; width_px: number; height_px: number };
  depth: { device_id: string; width_px: number; height_px: number } | null;
  depth_quantity: string | null;
  evidence: { reviewer: string; reviewed_on: string; residual_rms_m: number } | null;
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

export interface SessionTimeline {
  session_id: string;
  frame_count: number;
  dropped_recording_frames: number;
  nominal_source_interval_s: number | null;
  gap_count: number;
  gaps_truncated: boolean;
  gaps: { after_frame_id: number; before_frame_id: number; missing_frame_ids: number; source_gap_s: number; reason: string }[];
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
  status: (signal?: AbortSignal) => request<Status>("/api/status", { signal }),
  config: () => request<DetectorConfig>("/api/config"),
  updateConfig: (config: DetectorConfig) =>
    request<DetectorConfig>("/api/config", {
      method: "PUT",
      body: JSON.stringify(config),
    }),
  configHistory: () => request<ConfigRevision[]>("/api/config/history"),
  rollbackConfig: () => request<DetectorConfig>("/api/config/rollback", { method: "POST" }),
  calibrationProfiles: () => request<CalibrationSummary[]>("/api/calibration/profiles"),
  activeCalibration: () => request<CalibrationProfile | null>("/api/calibration/active"),
  importCalibration: (profile: unknown) => request<CalibrationSummary>("/api/calibration/profiles", { method: "POST", body: JSON.stringify(profile) }),
  activateCalibration: (profileId: string) => request<CalibrationProfile>(`/api/calibration/activate/${encodeURIComponent(profileId)}`, { method: "POST" }),
  rollbackCalibration: () => request<CalibrationProfile>("/api/calibration/rollback", { method: "POST" }),
  simulatedButton: (pressed: boolean) => request<{ accepted_simulated_action: boolean; state: string; simulated_action_count: number }>("/api/simulation/button", { method: "POST", body: JSON.stringify({ pressed }) }),
  simulatedTrack: () => request<Status>("/api/simulation/track", { method: "POST" }),
  sessions: () => request<Session[]>("/api/sessions"),
  timeline: (sessionId: string) => request<SessionTimeline>(`/api/sessions/${encodeURIComponent(sessionId)}/timeline`),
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
