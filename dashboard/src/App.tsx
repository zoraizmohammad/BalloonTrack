import { useEffect, useState } from "react";
import { api, type DatasetFrame, type DetectorConfig, type ExperimentSummary, type Session, type Status } from "./api";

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
          <div className="preview-unavailable">Waiting for the simulator stream</div>
        )}
      </div>
    </section>
  );
}

function Live({ status, connected, busy, onStop }: {
  status: Status | null;
  connected: boolean;
  busy: boolean;
  onStop: () => void;
}) {
  const target = status?.target?.detected ? status.target : null;
  const depth = status?.depth?.valid ? status.depth : null;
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
        <Metric label="Range to visible surface" value={fixed(depth?.range_m, 2)} unit="m" />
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
      <section className="panel notice-panel">
        <h2>Geometry readiness</h2>
        <p>Metric 3D association is unavailable until the separate camera and depth sensor are calibrated and validated. The color overlay uses image pixels only.</p>
      </section>
    </>
  );
}

const fields: { key: keyof DetectorConfig; label: string; min: number; max: number; step: number; unit: string; help: string }[] = [
  { key: "threshold", label: "Darkness threshold", min: 0, max: 255, step: 1, unit: "gray level", help: "Pixels below this brightness enter the candidate mask." },
  { key: "min_area_px", label: "Minimum area", min: 10, max: 100000, step: 1, unit: "px²", help: "Rejects small dark specks." },
  { key: "max_area_px", label: "Maximum area", min: 10, max: 307200, step: 1, unit: "px²", help: "Rejects broad dark regions." },
  { key: "prediction_ms", label: "Prediction horizon", min: 0, max: 500, step: 1, unit: "ms", help: "Short forward estimate for tracking comparison." },
];

export function configError(config: DetectorConfig): string | null {
  for (const field of fields) {
    const value = config[field.key];
    if (!Number.isFinite(value) || value < field.min || value > field.max) return `${field.label} must be between ${field.min} and ${field.max}.`;
  }
  if (config.min_area_px >= config.max_area_px) return "Maximum area must exceed minimum area.";
  return null;
}

function Tuning({ config, staged, setStaged, busy, onApply, onReset }: {
  config: DetectorConfig | null;
  staged: DetectorConfig | null;
  setStaged: (config: DetectorConfig) => void;
  busy: boolean;
  onApply: () => void;
  onReset: () => void;
}) {
  const dirty = JSON.stringify(config) !== JSON.stringify(staged);
  const validation = staged && configError(staged);
  return (
    <>
      <div className="section-title"><div><p className="eyebrow">Profile</p><h1>Detector tuning</h1><p>Edits are staged locally. Apply sends one validated configuration snapshot.</p></div></div>
      <section className="panel settings-panel">
        <div className="panel-heading"><h2>Conventional detector</h2><span className="panel-note">Simulation profile</span></div>
        {staged ? (
          <>
            <div className="settings-grid">
              {fields.map((field) => (
                <label className="setting" key={field.key}>
                  <span className="setting-head"><strong>{field.label}</strong><small>{field.unit}</small></span>
                  <input type="number" min={field.min} max={field.max} step={field.step} value={staged[field.key]}
                    onChange={(event) => setStaged({ ...staged, [field.key]: event.target.value === "" ? NaN : Number(event.target.value) })} />
                  <span className="setting-help">{field.help}</span>
                </label>
              ))}
            </div>
            {validation && <p className="form-error" role="alert">{validation}</p>}
            <div className="form-actions"><button className="secondary-button" disabled={!dirty || busy} onClick={onReset}>Discard edits</button><button className="primary-button" disabled={!dirty || !!validation || busy} onClick={onApply}>{busy ? "Applying…" : "Apply settings"}</button></div>
          </>
        ) : <p className="empty-message">Configuration is unavailable while the backend is disconnected.</p>}
      </section>
      <section className="panel notice-panel"><h2>Physical calibration</h2><p>Camera intrinsics, depth registration, and axis limits require measured device profiles. Those settings are not editable from this simulator panel.</p></section>
    </>
  );
}

function Sessions({ sessions, connected, busy, onStart, onStop, onRefresh }: {
  sessions: Session[];
  connected: boolean;
  busy: Task;
  onStart: () => void;
  onStop: () => void;
  onRefresh: () => void;
}) {
  const active = sessions.find((session) => session.ended_at == null);
  return (
    <>
      <div className="section-title"><div><p className="eyebrow">Evidence</p><h1>Recording sessions</h1><p>Recorded simulation observations remain labeled as synthetic.</p></div><div className="button-row"><button className="secondary-button" onClick={onRefresh} disabled={!connected || busy !== null}>Refresh</button>{active ? <button className="primary-button" onClick={onStop} disabled={!connected || busy !== null}>{busy === "finish" ? "Stopping…" : "Stop recording"}</button> : <button className="primary-button" onClick={onStart} disabled={!connected || busy !== null}>{busy === "start" ? "Starting…" : "Start recording"}</button>}</div></div>
      <section className="panel">
        <div className="panel-heading"><h2>Session history</h2><span className="panel-note">{sessions.length} sessions</span></div>
        {sessions.length ? <div className="table-scroll"><table><thead><tr><th>Session</th><th>Started</th><th>Status</th><th>Frames</th></tr></thead><tbody>{sessions.map((session) => <tr key={session.id}><td className="mono">{session.id}</td><td>{new Date(session.started_at).toLocaleString()}</td><td>{session.ended_at ? "Complete" : "Recording"}</td><td>{session.frame_count}</td></tr>)}</tbody></table></div> : <p className="empty-message">No sessions have been recorded yet.</p>}
      </section>
      <section className="panel notice-panel"><h2>Replay</h2><p>Replay remains isolated from physical outputs. Open recorded sessions through the backend replay command once media capture and event indexing are available.</p></section>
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
  const [frameId, setFrameId] = useState<number | null>(null);
  const [visibility, setVisibility] = useState("unlabeled");
  const [box, setBox] = useState<[string, string, string, string]>(["", "", "", ""]);

  useEffect(() => {
    if (!sessionId && sessions.length) setSessionId(sessions[0].id);
  }, [sessionId, sessions]);

  useEffect(() => {
    if (!sessionId || !connected) return;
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
    </>
  );
}

function Diagnostics({ status }: { status: Status | null }) {
  return (
    <>
      <div className="section-title"><div><p className="eyebrow">System</p><h1>Diagnostics</h1><p>Readiness information comes from the running backend.</p></div></div>
      <div className="detail-grid">
        <section className="panel"><div className="panel-heading"><h2>Readiness blockers</h2></div>{status?.blockers.length ? <ul className="blocker-list">{status.blockers.map((blocker) => <li key={blocker}>{blocker}</li>)}</ul> : <p className="empty-message">{status ? "No blockers reported by this mode." : "Backend status is unavailable."}</p>}</section>
        <section className="panel"><div className="panel-heading"><h2>Runtime</h2></div><dl className="data-list"><div><dt>Mode</dt><dd>{status?.mode ?? "Unavailable"}</dd></div><div><dt>Frame</dt><dd>{status?.frame_id ?? "Unavailable"}</dd></div><div><dt>Runtime clock</dt><dd>{status ? `${fixed(status.monotonic_ms / 1000)} s` : "Unavailable"}</dd></div><div><dt>Controller state</dt><dd>{status?.controller.state ?? "Unavailable"}</dd></div></dl></section>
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
    const refresh = async () => {
      try {
        const next = await api.status();
        if (active) { setStatus(next); setConnected(true); }
      } catch {
        if (active) { setConnected(false); setStatus(null); }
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
    if (!staged || configError(staged)) return;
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
        <nav aria-label="Main navigation">{pages.map((item) => <button key={item.id} className={page === item.id ? "nav-item active" : "nav-item"} onClick={() => setPage(item.id)}><span className="nav-dot" />{item.label}</button>)}</nav>
        <div className="sidebar-foot"><span className="foot-label">Operation mode</span><strong className={`mode-badge ${mode}`}>{mode}</strong><span>Physical outputs remain disabled until hardware validation.</span></div>
      </aside>
      <main className="main-content">
        <header className="topbar"><span className="topbar-label">SYSTEM CONSOLE <span>/</span> {pages.find((item) => item.id === page)?.label.toUpperCase()}</span><span className={connected ? "connection connected" : "connection"}><span />{connected ? "Backend connected" : "Backend disconnected"}</span></header>
        <div className="content-wrap">
          {message && <div className="toast" role="status"><span>{message}</span><button aria-label="Dismiss message" onClick={() => setMessage(null)}>×</button></div>}
          {page === "live" && <Live status={status} connected={connected} busy={busy === "stop"} onStop={() => void perform("stop", api.stop, "Controller stopped and disarmed.")} />}
          {page === "tuning" && <Tuning config={config} staged={staged} setStaged={setStaged} busy={busy === "apply"} onApply={() => void applyConfig()} onReset={() => setStaged(config)} />}
          {page === "sessions" && <Sessions sessions={sessions} connected={connected} busy={busy} onStart={() => void perform("start", api.startSession, "Recording started.")} onStop={() => void perform("finish", api.stopSession, "Recording stopped.")} onRefresh={() => void api.sessions().then(setSessions).catch((error: Error) => setMessage(error.message))} />}
          {page === "dataset" && <Dataset sessions={sessions} connected={connected} busy={busy} onSave={(sessionId, frameId, visible, box) => perform("label", () => api.saveLabel(sessionId, frameId, visible, box), "Manual label saved.")} setMessage={setMessage} />}
          {page === "diagnostics" && <Diagnostics status={status} />}
        </div>
      </main>
    </div>
  );
}
