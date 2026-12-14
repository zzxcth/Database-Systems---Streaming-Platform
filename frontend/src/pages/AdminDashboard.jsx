import { useEffect, useState } from "react";
import { getStatistics, getPipelineStatus, checkPipelineChanges, runPipeline, pipelineEnabled } from "../services/api";
import StatCard from "../components/StatCard";

export default function AdminDashboard() {
  const [stats, setStats] = useState(null);
  const [status, setStatus] = useState(null);
  const [changes, setChanges] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmPublish, setConfirmPublish] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([getStatistics(), getPipelineStatus()])
      .then(([s, p]) => { if (active) { setStats(s); setStatus(p); } })
      .catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, []);

  async function perform(action) {
    setBusy(true); setError(""); setResult(null); setConfirmPublish(false);
    try {
      if (action === "check") {
        setChanges(await checkPipelineChanges());
      } else {
        const outcome = await runPipeline(action === "publish");
        setResult(outcome);
        setChanges(null);
      }
      const [s, p] = await Promise.all([getStatistics(), getPipelineStatus()]);
      setStats(s); setStatus(p);
    } catch (e) {
      setError(`${e.message}. Check pipeline status before retrying a publication.`);
    } finally { setBusy(false); }
  }
  const p = stats?.platform;
  const a = stats?.user_activity;
  const r = stats?.recommendation;
  return (
    <main>
      <p className="eyebrow">SYSTEM ADMINISTRATION</p>
      <h1>Data &amp; ML Overview</h1>
      <p className="muted">Live API mode · Google Cloud SQL</p>
      {error && <p role="alert" className="pipeline-error">{error}</p>}
      <h2>Platform overview</h2>
      <div className="stat-grid">
        <StatCard label="Accounts" value={p?.total_accounts} />
        <StatCard label="Profiles" value={p?.total_profiles} />
        <StatCard label="Total content" value={p?.total_titles} />
        <StatCard label="Movies" value={p?.total_movies} />
        <StatCard label="TV series" value={p?.total_series} />
      </div>
      <h2>User engagement</h2>
      <div className="stat-grid">
        <StatCard label="Watch records" value={a?.total_watch_records} />
        <StatCard label="Completed watches" value={a?.completed_watches} />
        <StatCard label="Completion rate (%)" value={a?.completion_rate} />
        <StatCard label="Ratings" value={a?.total_ratings} />
        <StatCard label="Average rating (/5)" value={a?.average_rating} />
      </div>
      <h2>Recommendations</h2>
      <div className="stat-grid">
        <StatCard label="Stored recommendations" value={r?.total_recommendations} />
        <StatCard label="Latest batch size" value={r?.latest_batch_count} />
        <StatCard label="All-time catalog coverage (%)" value={stats?.coverage} />
      </div>
      <section className="panel">
        <h2>ML pipeline management</h2>
        <p>Latest SQL batch: {status?.latest_sql_batch?.date ?? "Unavailable"}</p>
        <p>Published today (New York): {status ? (status.published_today ? "Yes" : "No") : "Unknown"}</p>
        <p>Local checkpoint matches SQL: {status ? (status.checkpoint_matches_sql ? "Yes" : "No") : "Unknown"}</p>
        <p className="muted">Preview does not publish recommendations. Publication is limited to one non-empty batch per day.</p>
        <div className="pipeline-actions">
          <button className="secondary" disabled={busy || !pipelineEnabled} onClick={() => perform("check")}>Check changes</button>
          <button className="secondary" disabled={busy || !pipelineEnabled} onClick={() => perform("preview")}>Preview pipeline</button>
          <button className="primary" disabled={busy || !pipelineEnabled || !status || status.published_today} onClick={() => setConfirmPublish(true)}>Run &amp; publish</button>
        </div>
        {confirmPublish && <div className="panel"><p>Publish a new recommendation batch to the shared Cloud SQL database?</p><div className="pipeline-actions"><button className="primary" onClick={() => perform("publish")} disabled={busy}>Confirm publication</button><button className="secondary" onClick={() => setConfirmPublish(false)}>Cancel</button></div></div>}
        {busy && <p role="status">Processing…</p>}
        {changes && <div className="pipeline-result" role="status"><p>Required action: <strong>{changes.action}</strong></p><p>Catalog changes: {changes.catalog_changes?.join(", ") || "None"}</p><p>Behavior changes: {changes.behavior_changes?.join(", ") || "None"}</p></div>}
        {result && <div className="pipeline-result" role="status"><p>Status: <strong>{result.status === "success" ? "Published" : result.status}</strong></p>{result.reason && <p>Reason: {result.reason}</p>}{result.action && <p>Action: {result.action}</p>}{result.profiles != null && <p>Profiles: {result.profiles} · Recommendations: {result.recommendations}</p>}{result.publication && <p>Published rows: {result.publication.rows} · Date: {result.publication.publication_date}</p>}{result.checkpoint_saved === false && <p>SQL publication succeeded, but local checkpoint could not be saved.</p>}</div>}
      </section>
    </main>
  );
}
