import { useEffect, useState } from "react";
import { api, type BaselineComparison, type CalibrationProfile, type CalibrationSummary, type ConfigRevision, type DatasetFrame, type DetectorConfig, type ExperimentSummary, type ReplayAction, type ReplayStatus, type Session, type SessionTimeline, type Status } from "./api";

type Page = "live" | "tuning" | "sessions" | "dataset" | "diagnostics";
type Task = "stop" | "start" | "finish" | "apply" | "label" | null;

const pages: { id: Page; label: string }[] = [
  { id: "live", label: "Live" },
  { id: "tuning", label: "Calibration & tuning" },
  { id: "sessions", label: "Sessions" },
  { id: "dataset", label: "Dataset & evaluation" },
  { id: "diagnostics", label: "Diagnostics" },
];

function fixed(value: number | null | undefined, digits = 1): string {
  return value == null || !Number.isFinite(value) ? "Unavailable" : value.toFixed(digits);
}

export function formatRange(status: Status | null): string {
  if (status?.mode === "camera") return "Unavailable";
  return status?.depth?.valid ? fixed(status.depth.range_m, 2) : "Unavailable";
}

function Metric({ label, value, unit }: { label: string; value: string; unit?: string }) {
  return (
    <div className="metric">
      <span className="metric-label">{label}</span>
      <strong>{value}</strong>
      {unit && value !== "Unavailable" && <span className="metric-unit">{unit}</span>}
    </div>
  );
}

function Preview({ kind, label, connected }: { kind: "color" | "depth"; label: string; connected: boolean }) {
  return (
    <section className="panel preview-panel">
      <div className="panel-heading">
        <h2>{label}</h2>
        <span className="panel-note">{kind === "color" ? "Detector and prediction overlay" : "Independent depth stream"}</span>
      </div>
      <div className="preview-frame">
        {connected ? (
          <img src={`/api/preview/${kind}`} alt={`${label} live preview`} />
        ) : (
          <div className="preview-unavailable">Waiting for a fresh frame</div>
        )}
      </div>
    </section>
  );
}

function SimulatedAuthorizationPanel({ status, connected }: { status: Status; connected: boolean }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const controller = status.controller;

  async function send(action: "press" | "release" | "rearm") {
    setBusy(true);
    setMessage(null);
    try {
      if (action === "rearm") {
        await api.simulatedTrack();
        setMessage("Simulated tracking rearmed.");
      } else {
        const result = await api.simulatedButton(action === "press");
        setMessage(result.accepted_simulated_action ? "One simulated action accepted." : `Simulated button ${action} recorded. No action accepted.`);
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Simulation control failed.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel simulation-panel">
    <div className="panel-heading"><h2>Simulated authorization</h2><span className="panel-note">No physical output path</span></div>
    <p>One fresh simulated press while READY permits one simulated action. Release, then rearm tracking for another attempt.</p>
    <div className="simulation-actions">
      <button className="primary-button" disabled={!connected || busy || controller.button_pressed || controller.state !== "READY"} onClick={() => void send("press")}>Press simulated button</button>
      <button className="secondary-button" disabled={!connected || busy || !controller.button_pressed} onClick={() => void send("release")}>Release simulated button</button>
      <button className="secondary-button" disabled={!connected || busy || controller.button_pressed || controller.state !== "DISARMED"} onClick={() => void send("rearm")}>Rearm simulated tracking</button>
    </div>
    <p className="panel-note">Simulated actions: {controller.simulated_action_count ?? 0}</p>
    {message && <p role="status">{message}</p>}
  </section>;
}

function Live({ status, connected, busy, onStop }: {
  status: Status | null;
  connected: boolean;
  busy: boolean;
  onStop: () => void;
}) {
  if (!connected || !status) return <section className="panel"><h1>Live status unavailable</h1><p>The backend status stream stopped. Camera preview and visual lock have been cleared.</p></section>;
  if (status?.mode === "camera") return <CameraLive status={status} connected={connected} />;
  const target = status?.target?.detected ? status.target : null;
  const predictionAvailable = target && target.track_state !== "outlier" && target.predicted_x_px !== null && target.predicted_y_px !== null;
  return (
    <>
      <div className="section-title">
        <div>
          <p className="eyebrow">Observation</p>
          <h1>Live tracking</h1>
          <p>Color detection, separate depth sensing, and bounded controller state.</p>
        </div>
        <button className="stop-button" onClick={onStop} disabled={!connected || busy}>
          {busy ? "Stopping…" : "Stop and disarm"}
        </button>
      </div>
      <div className="preview-grid">
        <Preview kind="color" label="Color camera" connected={connected} />
        <Preview kind="depth" label="Depth sensor" connected={connected} />
      </div>
      <div className="metrics-grid">
        <Metric label="Color" value={fixed(status?.rates.color_hz)} unit="Hz" />
        <Metric label="Depth" value={fixed(status?.rates.depth_hz)} unit="Hz" />
        <Metric label="Processed" value={fixed(status?.rates.processed_hz)} unit="Hz" />
        <Metric label="Range to visible surface" value={formatRange(status)} unit="m" />
      </div>
      <div className="detail-grid">
        <section className="panel">
          <div className="panel-heading"><h2>Target estimate</h2><span className="panel-note">Color image pixels</span></div>
          {target ? (
            <dl className="data-list">
              <div><dt>Measured centroid</dt><dd>{fixed(target.x_px)} × {fixed(target.y_px)} px</dd></div>
              <div><dt>Track state</dt><dd>{target.track_state ?? "Unavailable"}</dd></div>
              <div><dt>Predicted position</dt><dd>{predictionAvailable ? `${fixed(target.predicted_x_px)} × ${fixed(target.predicted_y_px)} px` : "Unavailable"}</dd></div>
              <div><dt>Uncertainty</dt><dd>{fixed(target.uncertainty_px)} px</dd></div>
              <div><dt>Frame</dt><dd>#{status?.frame_id}</dd></div>
            </dl>
          ) : <p className="empty-message">No accepted target in the current frame.</p>}
        </section>
        <section className="panel">
          <div className="panel-heading"><h2>Controller</h2><span className="panel-note">Commanded orientation</span></div>
          <dl className="data-list">
            <div><dt>State</dt><dd>{status?.controller.state ?? "Unavailable"}</dd></div>
            <div><dt>Yaw command</dt><dd>{fixed(status?.controller.yaw_deg)}°</dd></div>
            <div><dt>Pitch command</dt><dd>{fixed(status?.controller.pitch_deg)}°</dd></div>
            <div><dt>Physical button</dt><dd>{status?.mode === "simulation" ? "Simulated only" : status?.controller.button_pressed ? "Pressed" : "Released"}</dd></div>
          </dl>
          {!status?.controller.feedback_available && <p className="caution">Measured servo feedback is unavailable. Angles above are commands.</p>}
        </section>
      </div>
      {status?.mode === "simulation" && <SimulatedAuthorizationPanel status={status} connected={connected} />}
      <section className="panel notice-panel">
        <h2>Geometry readiness</h2>
        <p>Metric 3D association is unavailable until the separate camera and depth sensor are calibrated and validated. The color overlay uses image pixels only.</p>
      </section>
    </>
  );
}

function CameraLive({ status, connected }: { status: Status; connected: boolean }) {
  const state = status.visual_state ?? "NO_CAMERA";
  const fresh = connected && status.camera?.health === "OK" && state !== "STALE";
  const target = fresh ? status.target : null;
  return <>
    <div className="section-title"><div><p className="eyebrow">Observation only</p><h1>Live camera</h1><p>Visual tracking within the fixed camera field of view. No mechanical output is connected.</p><a href="/recordings">Record camera clips</a></div><strong className="mode-badge camera">{state}</strong></div>
    <div className="preview-grid camera-preview-grid"><Preview kind="color" label="RGB camera" connected={fresh} /></div>
    <div className="metrics-grid">
      <Metric label="Capture" value={fixed(status.rates.color_hz)} unit="Hz" />
      <Metric label="Inference" value={fixed(status.rates.processed_hz)} unit="Hz" />
      <Metric label="Preview processing" value={fixed(status.preview_processing_hz)} unit="Hz" />
      <Metric label="Receipt age" value={fixed(status.receipt_age_ms)} unit="ms" />
      <Metric label="Result age" value={fixed(status.result_age_ms)} unit="ms" />
      <Metric label="Processing" value={fixed(status.processing_latency_ms)} unit="ms" />
      <Metric label="Overwritten frames" value={String(status.camera?.overwritten_frames ?? 0)} />
      <Metric label="Range" value={formatRange(status)} />
    </div>
    <div className="detail-grid">
      <section className="panel"><div className="panel-heading"><h2>Visual selection</h2><span className="panel-note">Measured boxes and predicted markers differ in the preview</span></div>
        <dl className="data-list"><div><dt>State</dt><dd>{state}</dd></div><div><dt>Selected ID</dt><dd>{target?.track_id ?? "None"}{status.selection_changed ? " (selection changed)" : ""}</dd></div><div><dt>Measured center</dt><dd>{target?.detected ? `${fixed(target.x_px)} × ${fixed(target.y_px)} px` : "Unavailable"}</dd></div><div><dt>Predicted center</dt><dd>{target?.track_state === "PREDICTED" ? `${fixed(target.predicted_x_px)} × ${fixed(target.predicted_y_px)} px` : "Unavailable"}</dd></div><div><dt>Visual IDs</dt><dd>{status.tracks?.map((track) => `#${track.track_id} ${track.state}`).join(", ") || "None"}</dd></div><div><dt>Detections</dt><dd>{status.detections?.length ?? 0}</dd></div><div><dt>Frame sequence</dt><dd>{status.frame_id}</dd></div></dl>
      </section>
      <section className="panel"><div className="panel-heading"><h2>Camera and model</h2></div><dl className="data-list"><div><dt>Camera</dt><dd>{status.camera?.health ?? "NO_CAMERA"}</dd></div><div><dt>Device</dt><dd>{status.camera?.source ?? "Unavailable"}</dd></div><div><dt>Backend</dt><dd>{status.camera?.backend ?? "Unavailable"}</dd></div><div><dt>Resolution</dt><dd>{status.camera?.width_px && status.camera?.height_px ? `${status.camera.width_px} × ${status.camera.height_px}` : "Unavailable"}</dd></div><div><dt>Requested / reported FPS</dt><dd>{fixed(status.camera?.requested_fps)} / {fixed(status.camera?.reported_fps)}</dd></div><div><dt>Detector</dt><dd>{status.detector?.health ?? "MODEL_MISSING"}</dd></div><div><dt>Read failures</dt><dd>{status.camera?.dropped_reads ?? 0}</dd></div></dl>
        {status.detector?.health === "MODEL_MISSING" && <p className="caution">No verified balloon weights are configured. Camera preview remains available; visual recognition is inactive.</p>}
        {status.detector?.health === "RED_CONTOUR_DEMO" && <p className="caution">Red contour demo only. Its boxes are color-based proposals, not validated balloon recognition.</p>}
        <p className="panel-note">Actual frame: {status.camera?.frame_width_px && status.camera?.frame_height_px ? `${status.camera.frame_width_px} × ${status.camera.frame_height_px}` : "Unavailable"} px. Backend readback is shown above; they may differ.</p>
        {!!Object.keys(status.camera?.requested_properties ?? {}).length && <p className="panel-note">Camera properties requested: {JSON.stringify(status.camera?.requested_properties)}; read back: {JSON.stringify(status.camera?.reported_properties)}. A successful set call does not establish the actual exposure or latency.</p>}
        {status.camera?.error && <p className="caution">{status.camera.error}</p>}
      </section>
    </div>
  </>;
}

type NumericConfigKey = "threshold" | "min_area_px" | "max_area_px" | "prediction_ms" | "score_threshold" | "min_visual_size_px" | "track_expiry_ms";
const fields: { key: NumericConfigKey; label: string; min: number; max: number; step: number; unit: string; help: string }[] = [
  { key: "threshold", label: "Darkness threshold", min: 0, max: 255, step: 1, unit: "gray level", help: "Pixels below this brightness enter the candidate mask." },
  { key: "min_area_px", label: "Minimum area", min: 10, max: 100000, step: 1, unit: "px²", help: "Rejects small dark specks." },
  { key: "max_area_px", label: "Maximum area", min: 10, max: 307200, step: 1, unit: "px²", help: "Rejects broad dark regions." },
  { key: "prediction_ms", label: "Prediction horizon", min: 0, max: 500, step: 1, unit: "ms", help: "Short forward estimate for tracking comparison." },
];
const cameraFields: typeof fields = [
  { key: "score_threshold", label: "Balloon score", min: 0.01, max: 1, step: 0.01, unit: "confidence", help: "Minimum model confidence for a balloon box." },
  { key: "min_visual_size_px", label: "Minimum box side", min: 2, max: 1000, step: 1, unit: "px", help: "Rejects boxes too small for visual tracking." },
  { key: "track_expiry_ms", label: "Track expiry", min: 50, max: 5000, step: 10, unit: "ms", help: "Maximum time since a measured observation before the visual ID is released." },
];

export function configError(config: DetectorConfig, cameraMode = false): string | null {
  for (const field of cameraMode ? cameraFields : fields) {
    const value = config[field.key];
    if (!Number.isFinite(value) || value < field.min || value > field.max) return `${field.label} must be between ${field.min} and ${field.max}.`;
  }
  if (config.min_area_px >= config.max_area_px) return "Maximum area must exceed minimum area.";
  if (cameraMode && config.roi) {
    const [x, y, width, height] = config.roi;
    if (![x, y, width, height].every(Number.isFinite) || Math.min(x, y, width, height) < 0 || width <= 0 || height <= 0 || x + width > 1 || y + height > 1) return "ROI must be a nonempty normalized rectangle within the image.";
  }
  return null;
}

function ConfigHistory({ config, connected, onRollback }: { config: DetectorConfig | null; connected: boolean; onRollback: (config: DetectorConfig) => void }) {
  const [history, setHistory] = useState<ConfigRevision[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!config || !connected) return;
    void api.configHistory().then(setHistory).catch((failure: Error) => setError(failure.message));
  }, [config, connected]);

  async function rollback() {
    setBusy(true);
    setError(null);
    try {
      const restored = await api.rollbackConfig();
      onRollback(restored);
      setHistory(await api.configHistory());
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Rollback failed.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel history-panel">
    <div className="panel-heading"><h2>Detector history</h2><span className="panel-note">Saved revisions</span></div>
    <p>Rollback restores the previous detector snapshot and disarms simulated tracking.</p>
    <button className="secondary-button" disabled={!connected || busy || history.length < 2} onClick={() => void rollback()}>{busy ? "Restoring…" : "Roll back one revision"}</button>
    {error && <p className="form-error" role="alert">{error}</p>}
    <div className="history-list">{history.slice(0, 5).map((item) => <div key={item.revision}><strong>Revision {item.revision}</strong><span>{new Date(item.created_at).toLocaleString()}</span><span>Threshold {item.config.threshold}; area {item.config.min_area_px}–{item.config.max_area_px} px²; horizon {item.config.prediction_ms} ms</span></div>)}</div>
  </section>;
}

function CalibrationProfiles({ connected }: { connected: boolean }) {
  const [profiles, setProfiles] = useState<CalibrationSummary[]>([]);
  const [active, setActive] = useState<CalibrationProfile | null>(null);
  const [draftJson, setDraftJson] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function refresh() {
    const [nextProfiles, nextActive] = await Promise.all([api.calibrationProfiles(), api.activeCalibration()]);
    setProfiles(nextProfiles);
    setActive(nextActive);
  }

  useEffect(() => {
    if (!connected) { setMessage("Backend disconnected."); return; }
    void refresh().then(() => setMessage(null)).catch((error: Error) => setMessage(error.message));
  }, [connected]);

  async function change(action: () => Promise<unknown>, success: string) {
    setBusy(true);
    setMessage(null);
    try {
      await action();
      await refresh();
      setMessage(success);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Calibration operation failed.");
    } finally {
      setBusy(false);
    }
  }

  function importDraft() {
    let parsed: unknown;
    try {
      parsed = JSON.parse(draftJson);
    } catch {
      setMessage("Paste a valid JSON calibration profile.");
      return;
    }
    void change(() => api.importCalibration(parsed), "Calibration profile imported as an immutable revision.");
  }

  return <section className="panel calibration-panel">
    <div className="panel-heading"><h2>Calibration profiles</h2><span className="panel-note">Measured evidence required for metric use</span></div>
    {active ? <p>Active: <strong>{active.profile_id}</strong> · color {active.color.device_id} at {active.color.width_px} × {active.color.height_px} px · {active.depth ? `depth ${active.depth.device_id}` : "color-only draft"} · {active.evidence ? `reviewed by ${active.evidence.reviewer}` : "no validation evidence"}</p> : <p>No calibration profile is active. Metric geometry remains unavailable.</p>}
    <div className="calibration-list">{profiles.map((profile) => <div key={profile.profile_id}><strong>{profile.profile_id}</strong><span>{profile.active ? "Active" : new Date(profile.imported_at).toLocaleString()}</span><button className="secondary-button" disabled={!connected || busy || profile.active} onClick={() => void change(() => api.activateCalibration(profile.profile_id), "Calibration profile activated; tracking disarmed.")}>Activate</button></div>)}</div>
    <button className="secondary-button" disabled={!connected || busy || profiles.length < 2} onClick={() => void change(api.rollbackCalibration, "Previous calibration activation restored; tracking disarmed.")}>Roll back activation</button>
    <label className="calibration-import"><span>Import validated profile JSON</span><textarea value={draftJson} maxLength={65536} onChange={(event) => setDraftJson(event.target.value)} placeholder="Paste the output of the color calibration tool or a measured profile." /></label>
    <button className="primary-button" disabled={!connected || busy || !draftJson.trim()} onClick={importDraft}>Import profile</button>
    {message && <p role="status">{message}</p>}
  </section>;
}

function Tuning({ config, staged, setStaged, connected, busy, onApply, onReset, onRollback, cameraMode }: {
  config: DetectorConfig | null;
  staged: DetectorConfig | null;
  setStaged: (config: DetectorConfig) => void;
  connected: boolean;
  busy: boolean;
  onApply: () => void;
  onReset: () => void;
  onRollback: (config: DetectorConfig) => void;
  cameraMode: boolean;
}) {
  const dirty = JSON.stringify(config) !== JSON.stringify(staged);
  const validation = staged && configError(staged, cameraMode);
  return (
    <>
      <div className="section-title"><div><p className="eyebrow">Profile</p><h1>Detector tuning</h1><p>Edits are staged locally. Apply sends one validated configuration snapshot.</p></div></div>
      <section className="panel settings-panel">
        <div className="panel-heading"><h2>{cameraMode ? "Balloon model" : "Conventional detector"}</h2><span className="panel-note">{cameraMode ? "Camera profile" : "Simulation profile"}</span></div>
        {staged ? (
          <>
            <div className="settings-grid">
              {(cameraMode ? cameraFields : fields).map((field) => (
                <label className="setting" key={field.key}>
                  <span className="setting-head"><strong>{field.label}</strong><small>{field.unit}</small></span>
                  <input type="number" min={field.min} max={field.max} step={field.step} value={staged[field.key]}
                    onChange={(event) => setStaged({ ...staged, [field.key]: event.target.value === "" ? NaN : Number(event.target.value) })} />
                  <span className="setting-help">{field.help}</span>
                </label>
              ))}
            </div>
            {cameraMode && <label className="setting"><span className="setting-head"><strong>Region of interest</strong><small>normalized x, y, width, height</small></span><input aria-label="Region of interest" value={staged.roi?.join(", ") ?? ""} placeholder="Full frame" onChange={(event) => {
              const value = event.target.value.trim();
              setStaged({ ...staged, roi: value ? value.split(",").map(Number) as [number, number, number, number] : null });
            }} /><span className="setting-help">Leave empty for the full image. Values are fractions from 0 to 1.</span></label>}
            {validation && <p className="form-error" role="alert">{validation}</p>}
            {cameraMode && <button className="secondary-button" disabled={busy} onClick={() => setStaged({ ...staged, score_threshold: 0.5, min_visual_size_px: 12, track_expiry_ms: 500, roi: null })}>Reset camera defaults</button>}
            <div className="form-actions"><button className="secondary-button" disabled={!dirty || busy} onClick={onReset}>Discard edits</button><button className="primary-button" disabled={!connected || !dirty || !!validation || busy} onClick={onApply}>{busy ? "Applying…" : "Apply settings"}</button></div>
          </>
        ) : <p className="empty-message">Configuration is unavailable while the backend is disconnected.</p>}
      </section>
      <ConfigHistory config={config} connected={connected} onRollback={onRollback} />
      {!cameraMode && <CalibrationProfiles connected={connected} />}
      <section className="panel notice-panel"><h2>Geometry</h2><p>{cameraMode ? "A single RGB camera provides image position only. Intrinsic calibration does not establish balloon range." : "Camera intrinsics, depth registration, and axis limits require measured device profiles. Those settings are not editable from this simulator panel."}</p></section>
    </>
  );
}

function ReplayControls() {
  const [replay, setReplay] = useState<ReplayStatus | null>(null);
  const [seekDraft, setSeekDraft] = useState<number | null>(null);
  const [speedDraft, setSpeedDraft] = useState<number | null>(null);
  const [seeking, setSeeking] = useState(false);
  const [speedEditing, setSpeedEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const refresh = () => void api.replayStatus().then((next) => {
      if (!active) return;
      setReplay(next);
      if (!seeking) setSeekDraft(next.frame_index);
      if (!speedEditing) setSpeedDraft(next.speed);
      setError(null);
    }).catch((failure: Error) => { if (active) setError(failure.message); });
    refresh();
    const timer = window.setInterval(refresh, 1000);
    return () => { active = false; window.clearInterval(timer); };
  }, [seeking, speedEditing]);

  async function control(action: ReplayAction) {
    setBusy(true);
    setError(null);
    try {
      const next = await api.replayControl(action);
      setReplay(next);
      setSeekDraft(next.frame_index);
      setSpeedDraft(next.speed);
      setSeeking(false);
      setSpeedEditing(false);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Replay command failed.");
    } finally {
      setBusy(false);
    }
  }

  const frameCount = replay?.frame_count ?? 0;
  const current = seekDraft ?? replay?.frame_index ?? 0;
  return (
    <section className="panel replay-panel">
      <div className="panel-heading"><h2>Replay transport</h2><span className="panel-note">Recorded source clock</span></div>
      {replay ? <>
        <div className="replay-topline"><strong>{replay.paused ? "Paused" : "Playing"}</strong><span className="mono">Frame {frameCount ? replay.frame_index + 1 : 0} / {frameCount}</span><span className="mono">{fixed(replay.source_time_s, 2)} s</span></div>
        <label className="scrub-control"><span>Scrub to frame {frameCount ? current + 1 : 0}</span><input aria-label="Replay frame" type="range" min={0} max={Math.max(0, frameCount - 1)} value={Math.min(current, Math.max(0, frameCount - 1))} disabled={busy || frameCount < 2} onChange={(event) => { setSeekDraft(Number(event.target.value)); setSeeking(true); }} /></label>
        <div className="replay-actions"><button className="primary-button" disabled={busy || frameCount === 0} onClick={() => void control({ action: replay.paused ? "play" : "pause" })}>{busy ? "Working…" : replay.paused ? "Play" : "Pause"}</button><button className="secondary-button" disabled={busy || !seeking || frameCount === 0} onClick={() => void control({ action: "seek", frame_index: current })}>Seek to frame</button><label>Speed <select aria-label="Replay speed" value={speedDraft ?? replay.speed} disabled={busy} onChange={(event) => { setSpeedDraft(Number(event.target.value)); setSpeedEditing(true); }}>{[0.25, 0.5, 1, 1.5, 2].map((speed) => <option key={speed} value={speed}>{speed}×</option>)}</select></label><button className="secondary-button" disabled={busy || !speedEditing} onClick={() => void control({ action: "speed", speed: speedDraft ?? replay.speed })}>Apply speed</button></div>
      </> : <p className="empty-message">Waiting for replay status.</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <p className="replay-isolation">Replay cannot issue physical actuator or stock-toy commands.</p>
    </section>
  );
}

function Sessions({ sessions, connected, busy, mode, onStart, onStop, onRefresh }: {
  sessions: Session[];
  connected: boolean;
  busy: Task;
  mode: Status["mode"] | null;
  onStart: () => void;
  onStop: () => void;
  onRefresh: () => void;
}) {
  const active = sessions.find((session) => session.ended_at == null);
  const [selectedId, setSelectedId] = useState("");
  const [timeline, setTimeline] = useState<SessionTimeline | null>(null);
  const [timelineError, setTimelineError] = useState<string | null>(null);
  const selectedSession = sessions.find((session) => session.id === selectedId);
  useEffect(() => {
    if (!selectedId && sessions.length) setSelectedId(sessions[0].id);
  }, [selectedId, sessions]);
  useEffect(() => {
    if (!selectedId) return;
    let activeRequest = true;
    void api.timeline(selectedId).then((next) => {
      if (activeRequest) { setTimeline(next); setTimelineError(null); }
    }).catch((error: Error) => { if (activeRequest) setTimelineError(error.message); });
    return () => { activeRequest = false; };
  }, [selectedId, selectedSession?.frame_count, selectedSession?.ended_at]);
  return (
    <>
      <div className="section-title"><div><p className="eyebrow">Evidence</p><h1>Recording sessions</h1><p>Recorded simulation observations remain labeled as synthetic.</p></div><div className="button-row"><button className="secondary-button" onClick={onRefresh} disabled={!connected || busy !== null}>Refresh</button>{mode !== "replay" && (active ? <button className="primary-button" onClick={onStop} disabled={!connected || busy !== null}>{busy === "finish" ? "Stopping…" : "Stop recording"}</button> : <button className="primary-button" onClick={onStart} disabled={!connected || busy !== null}>{busy === "start" ? "Starting…" : "Start recording"}</button>)}</div></div>
      {mode === "replay" && <ReplayControls />}
      <section className="panel">
        <div className="panel-heading"><h2>Session history</h2><span className="panel-note">{sessions.length} sessions</span></div>
        {sessions.length ? <div className="table-scroll"><table><thead><tr><th>Session</th><th>Started</th><th>Status</th><th>Frames</th><th>Timeline</th></tr></thead><tbody>{sessions.map((session) => <tr key={session.id}><td className="mono">{session.id}</td><td>{new Date(session.started_at).toLocaleString()}</td><td>{session.ended_at ? "Complete" : "Recording"}</td><td>{session.frame_count}</td><td><button className="secondary-button" onClick={() => setSelectedId(session.id)}>Inspect</button></td></tr>)}</tbody></table></div> : <p className="empty-message">No sessions have been recorded yet.</p>}
      </section>
      {selectedId && <section className="panel timeline-panel">
        <div className="panel-heading"><h2>Source timeline</h2><span className="panel-note mono">{selectedId}</span></div>
        {timelineError && <p className="form-error" role="alert">{timelineError}</p>}
        {timeline?.session_id === selectedId ? <>
          <div className="timeline-summary"><span>{timeline.frame_count} recorded frames</span><span>{timeline.dropped_recording_frames} dropped by writer</span><span>{timeline.gap_count} source gaps or timestamp errors</span><span>Median interval {fixed(timeline.nominal_source_interval_s, 3)} s</span></div>
          {timeline.gaps.length ? <ul className="gap-list">{timeline.gaps.map((gap) => <li key={`${gap.after_frame_id}-${gap.before_frame_id}`}><strong>#{gap.after_frame_id} to #{gap.before_frame_id}</strong><span>{gap.reason.replaceAll("_", " ")}; {gap.missing_frame_ids} missing IDs; {fixed(gap.source_gap_s, 3)} s source interval</span></li>)}</ul> : <p className="empty-message">No gaps found in the recorded source timeline.</p>}
          {timeline.gaps_truncated && <p className="panel-note">Showing the first 200 gap markers.</p>}
        </> : <p className="empty-message">Loading timeline.</p>}
      </section>}
      {mode !== "replay" && <section className="panel notice-panel"><h2>Replay</h2><p>Replay remains isolated from physical outputs. Open a recorded session with the backend replay command to use the transport controls.</p></section>}
    </>
  );
}

function Dataset({ sessions, connected, busy, onSave, setMessage }: {
  sessions: Session[];
  connected: boolean;
  busy: Task;
  onSave: (sessionId: string, frameId: number, visible: boolean, box: [number, number, number, number] | null) => Promise<boolean>;
  setMessage: (message: string) => void;
}) {
  const [sessionId, setSessionId] = useState("");
  const [frames, setFrames] = useState<DatasetFrame[]>([]);
  const [summary, setSummary] = useState<ExperimentSummary | null>(null);
  const [comparison, setComparison] = useState<BaselineComparison | null>(null);
  const [comparing, setComparing] = useState(false);
  const [frameId, setFrameId] = useState<number | null>(null);
  const [visibility, setVisibility] = useState("unlabeled");
  const [box, setBox] = useState<[string, string, string, string]>(["", "", "", ""]);

  useEffect(() => {
    if (!sessionId && sessions.length) setSessionId(sessions[0].id);
  }, [sessionId, sessions]);

  useEffect(() => {
    if (!sessionId || !connected) return;
    setComparison(null);
    let active = true;
    const refresh = () => {
      void api.frames(sessionId).then((nextFrames) => {
        if (!active) return;
        setFrames(nextFrames);
        setFrameId((current) => nextFrames.some((frame) => frame.frame_id === current) ? current : nextFrames[0]?.frame_id ?? null);
      }).catch((error: Error) => { if (active) setMessage(error.message); });
      void api.summary(sessionId).then((nextSummary) => { if (active) setSummary(nextSummary); }).catch(() => undefined);
    };
    refresh();
    const timer = window.setInterval(refresh, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [sessionId, connected, setMessage]);

  const selected = frames.find((frame) => frame.frame_id === frameId) ?? null;
  useEffect(() => {
    if (!selected) return;
    setVisibility(selected.label === null ? "unlabeled" : selected.label.visible ? "visible" : "absent");
    setBox(selected.label?.box?.map(String) as [string, string, string, string] ?? ["", "", "", ""]);
  }, [selected]);

  const selectedSession = sessions.find((session) => session.id === sessionId);
  const numbers = box.map(Number);
  const boxValid = box.every((part) => part.trim() !== "") && numbers.every(Number.isFinite) && numbers[0] >= 0 && numbers[1] >= 0 && numbers[2] > 0 && numbers[3] > 0;
  const canSave = selected !== null && visibility !== "unlabeled" && (visibility === "absent" || boxValid) && busy === null && connected;

  async function save() {
    if (!selected || !canSave) return;
    const saved = await onSave(sessionId, selected.frame_id, visibility === "visible", visibility === "visible" ? numbers as [number, number, number, number] : null);
    if (!saved) return;
    const [nextFrames, nextSummary] = await Promise.all([api.frames(sessionId), api.summary(sessionId)]);
    setFrames(nextFrames);
    setSummary(nextSummary);
    setComparison(null);
  }

  async function compare() {
    if (!sessionId) return;
    setComparing(true);
    try {
      setComparison(await api.compare(sessionId));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Baseline comparison failed.");
    } finally {
      setComparing(false);
    }
  }

  return (
    <>
      <div className="section-title"><div><p className="eyebrow">Manual review</p><h1>Dataset & evaluation</h1><p>Ground-truth labels are entered by a reviewer, never copied from detector output.</p></div></div>
      <section className="panel dataset-toolbar">
        <label><span>Recording session</span><select value={sessionId} onChange={(event) => { setSessionId(event.target.value); setFrames([]); setSummary(null); setFrameId(null); }}>{sessions.length ? sessions.map((session) => <option key={session.id} value={session.id}>{session.id}</option>) : <option value="">No sessions available</option>}</select></label>
        <span className="source-tag">{selectedSession?.mode === "simulation" ? "SYNTHETIC SOURCE" : selectedSession?.mode ? selectedSession.mode.toUpperCase() : "PROVENANCE UNAVAILABLE"}</span>
      </section>
      <div className="dataset-grid">
        <section className="panel frame-list"><div className="panel-heading"><h2>Captured frames</h2><span className="panel-note">{frames.length} indexed</span></div><div className="frame-list-scroll">{frames.map((frame) => <button key={frame.frame_id} className={frame.frame_id === frameId ? "frame-item selected" : "frame-item"} onClick={() => setFrameId(frame.frame_id)}><span className="mono">#{frame.frame_id}</span><span>{fixed(frame.time_s, 2)} s</span><span className={frame.label ? "label-status labeled" : "label-status"}>{frame.label ? frame.label.visible ? "Target" : "Negative" : "Unlabeled"}</span></button>)}{!frames.length && <p className="empty-message">Record a session to collect reviewable frames.</p>}</div></section>
        <section className="panel frame-review"><div className="panel-heading"><h2>Frame review</h2><span className="panel-note">{selected ? `Frame #${selected.frame_id}` : "Select a frame"}</span></div>{selected ? <><div className="review-image"><img key={`${sessionId}-${selected.frame_id}`} src={`/api/datasets/frame/${encodeURIComponent(sessionId)}/${selected.frame_id}/color`} alt={`Recorded frame ${selected.frame_id}`} /></div><p className="review-note">Detector suggestion: {selected.detected ? `${fixed(selected.detected.x_px)} × ${fixed(selected.detected.y_px)} px` : "No target"}. Review the image before saving a manual label.</p><div className="annotation-form"><label><span>Target visibility</span><select value={visibility} onChange={(event) => setVisibility(event.target.value)}><option value="unlabeled">Unlabeled</option><option value="visible">Visible target</option><option value="absent">No visible target</option></select></label>{visibility === "visible" && <div className="box-fields">{(["X", "Y", "Width", "Height"] as const).map((label, index) => <label key={label}><span>{label} (px)</span><input type="number" min={0} value={box[index]} onChange={(event) => setBox(box.map((part, partIndex) => partIndex === index ? event.target.value : part) as [string, string, string, string])} /></label>)}</div>}{visibility === "visible" && !boxValid && <p className="form-error">Enter a bounding box with nonnegative origin and positive width and height.</p>}<button className="primary-button" disabled={!canSave} onClick={() => void save()}>{busy === "label" ? "Saving…" : "Save manual label"}</button></div></> : <p className="empty-message">Select a captured frame to review its image and label.</p>}</section>
      </div>
      <section className="panel summary-panel"><div className="panel-heading"><h2>Held-out review summary</h2><span className="panel-note">Manually labeled frames only</span></div>{summary ? <div className="summary-grid"><Metric label="Labeled" value={String(summary.labeled_frames)} /><Metric label="Unlabeled" value={String(summary.unlabeled_frames)} /><Metric label="Visible targets" value={String(summary.positive_frames)} /><Metric label="Negative frames" value={String(summary.negative_frames)} /><Metric label="Detection recall" value={summary.detection_recall == null ? "Unavailable" : fixed(summary.detection_recall * 100)} unit="%" /><Metric label="False positive rate" value={summary.false_positive_rate == null ? "Unavailable" : fixed(summary.false_positive_rate * 100)} unit="%" /><Metric label="Median localization error" value={fixed(summary.median_localization_error_px)} unit="px" /></div> : <p className="empty-message">Select a recorded session for a labeled-frame summary.</p>}</section>
      <section className="panel comparison-panel"><div className="panel-heading"><h2>Tracking baseline comparison</h2><span className="panel-note">Offline image-space evidence</span></div>
        <p>Latest observation, filtered estimate, and bounded prediction are compared with manual future-position labels on the same recording. No physical contact result is inferred.</p>
        {selectedSession?.mode === "camera" ? <p className="panel-note">The simulation-only dark-contour baseline is unavailable for camera recordings. Review model suggestions and manual labels here.</p> : <button className="secondary-button" disabled={!connected || !sessionId || comparing} onClick={() => void compare()}>{comparing ? "Comparing…" : "Compare baselines"}</button>}
        {comparison && <><p className="panel-note">{comparison.labeled_visible_frames} visible labels; horizon {comparison.prediction_horizon_ms} ms; label skew at most {comparison.maximum_label_skew_ms} ms.</p><div className="summary-grid">{(["latest", "filtered", "predicted"] as const).map((name) => <Metric key={name} label={`${name} median error (${comparison[name].count} samples)`} value={fixed(comparison[name].median_error_px)} unit="px" />)}</div></>}
      </section>
    </>
  );
}

function Diagnostics({ status }: { status: Status | null }) {
  return (
    <>
      <div className="section-title"><div><p className="eyebrow">System</p><h1>Diagnostics</h1><p>Readiness information comes from the running backend.</p></div></div>
      <div className="detail-grid">
        <section className="panel"><div className="panel-heading"><h2>Readiness blockers</h2></div>{status?.blockers.length ? <ul className="blocker-list">{status.blockers.map((blocker) => <li key={blocker}>{blocker}</li>)}</ul> : <p className="empty-message">{status ? "No blockers reported by this mode." : "Backend status is unavailable."}</p>}</section>
        <section className="panel"><div className="panel-heading"><h2>Runtime</h2></div><dl className="data-list"><div><dt>Mode</dt><dd>{status?.mode ?? "Unavailable"}</dd></div><div><dt>Frame</dt><dd>{status?.frame_id ?? "Unavailable"}</dd></div><div><dt>Runtime clock</dt><dd>{status ? `${fixed(status.monotonic_ms / 1000)} s` : "Unavailable"}</dd></div>{status?.mode === "camera" ? <><div><dt>Camera health</dt><dd>{status.camera?.health ?? "NO_CAMERA"}</dd></div><div><dt>Detector health</dt><dd>{status.detector?.health ?? "MODEL_MISSING"}</dd></div><div><dt>Visual state</dt><dd>{status.visual_state ?? "Unavailable"}</dd></div><div><dt>Timestamp</dt><dd>{status.receipt_timestamp_kind ?? "Host receipt only"}</dd></div><div><dt>Model SHA-256</dt><dd className="mono">{status.detector?.weights_sha256 ?? "Unavailable"}</dd></div><div><dt>Model license</dt><dd>{status.detector?.license ?? "Unavailable"}</dd></div></> : <><div><dt>Controller state</dt><dd>{status?.controller.state ?? "Unavailable"}</dd></div><div><dt>Simulated protocol session</dt><dd>{status?.controller.protocol_session ?? "Unavailable"}</dd></div><div><dt>Rejected protocol frames</dt><dd>{status?.controller.protocol_rejected_frames ?? "Unavailable"}</dd></div></>}</dl></section>
      </div>
    </>
  );
}

export function App() {
  const [page, setPage] = useState<Page>("live");
  const [status, setStatus] = useState<Status | null>(null);
  const [connected, setConnected] = useState(false);
  const [config, setConfig] = useState<DetectorConfig | null>(null);
  const [staged, setStaged] = useState<DetectorConfig | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [busy, setBusy] = useState<Task>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let inFlight = false;
    const refresh = async () => {
      if (inFlight) return;
      inFlight = true;
      const abort = new AbortController();
      const timeout = window.setTimeout(() => abort.abort(), 2000);
      try {
        const next = await api.status(abort.signal);
        if (active) { setStatus(next); setConnected(true); }
      } catch {
        if (active) { setConnected(false); setStatus(null); }
      } finally {
        window.clearTimeout(timeout);
        inFlight = false;
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 750);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    if (!connected) return;
    void api.config().then((next) => { setConfig(next); setStaged((current) => current ?? next); }).catch(() => undefined);
  }, [connected]);

  useEffect(() => {
    if (!connected || (page !== "sessions" && page !== "dataset")) return;
    const refresh = () => void api.sessions().then(setSessions).catch(() => undefined);
    refresh();
    const timer = window.setInterval(refresh, 2000);
    return () => window.clearInterval(timer);
  }, [connected, page]);

  async function perform(task: Exclude<Task, null>, action: () => Promise<unknown>, success: string): Promise<boolean> {
    setBusy(task);
    setMessage(null);
    try {
      await action();
      setMessage(success);
      if (task === "start" || task === "finish") setSessions(await api.sessions());
      if (task === "stop") setStatus(await api.status());
      return true;
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Operation failed.");
      return false;
    } finally {
      setBusy(null);
    }
  }

  async function applyConfig() {
    if (!staged || configError(staged, status?.mode === "camera")) return;
    await perform("apply", async () => {
      const saved = await api.updateConfig(staged);
      setConfig(saved);
      setStaged(saved);
    }, "Detector settings applied.");
  }

  const mode = status?.mode ?? "disconnected";
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">BT</div><div><strong>BalloonTrack</strong><span>Engineering console</span></div></div>
        <nav aria-label="Main navigation">
          {pages.map((item) => <button key={item.id} className={page === item.id ? "nav-item active" : "nav-item"} onClick={() => setPage(item.id)}><span className="nav-dot" />{item.label}</button>)}
          {mode === "simulation" && <a className="nav-item" href="/console"><span className="nav-dot" />Simulation console</a>}
        </nav>
        <div className="sidebar-foot"><span className="foot-label">Operation mode</span><strong className={`mode-badge ${mode}`}>{mode}</strong><span>Physical outputs remain disabled until hardware validation.</span></div>
      </aside>
      <main className="main-content">
        <header className="topbar"><span className="topbar-label">SYSTEM CONSOLE <span>/</span> {pages.find((item) => item.id === page)?.label.toUpperCase()}</span><span className={connected ? "connection connected" : "connection"}><span />{connected ? "Backend connected" : "Backend disconnected"}</span></header>
        <div className="content-wrap">
          {message && <div className="toast" role="status"><span>{message}</span><button aria-label="Dismiss message" onClick={() => setMessage(null)}>×</button></div>}
          {page === "live" && <Live status={status} connected={connected} busy={busy === "stop"} onStop={() => void perform("stop", api.stop, "Controller stopped and disarmed.")} />}
          {page === "tuning" && <Tuning config={config} staged={staged} setStaged={setStaged} connected={connected} busy={busy === "apply"} cameraMode={status?.mode === "camera"} onApply={() => void applyConfig()} onReset={() => setStaged(config)} onRollback={(restored) => { setConfig(restored); setStaged(restored); setMessage("Previous detector revision restored."); }} />}
          {page === "sessions" && <Sessions sessions={sessions} connected={connected} busy={busy} mode={status?.mode ?? null} onStart={() => void perform("start", api.startSession, "Recording started.")} onStop={() => void perform("finish", api.stopSession, "Recording stopped.")} onRefresh={() => void api.sessions().then(setSessions).catch((error: Error) => setMessage(error.message))} />}
          {page === "dataset" && <Dataset sessions={sessions} connected={connected} busy={busy} onSave={(sessionId, frameId, visible, box) => perform("label", () => api.saveLabel(sessionId, frameId, visible, box), "Manual label saved.")} setMessage={setMessage} />}
          {page === "diagnostics" && <Diagnostics status={status} />}
        </div>
      </main>
    </div>
  );
}
