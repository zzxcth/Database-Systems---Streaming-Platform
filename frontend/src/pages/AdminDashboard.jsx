import { useEffect, useState } from "react";
import {
  getStatistics,
  runPipeline,
  mockMode,
  pipelineEnabled,
} from "../services/api";
import StatCard from "../components/StatCard";
export default function AdminDashboard() {
  const [stats, setStats] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    getStatistics()
      .then(setStats)
      .catch((e) => setMessage(e.message));
  }, []);
  async function run() {
    setBusy(true);
    setMessage("");
    try {
      const result = await runPipeline();
      setMessage(result?.message || "Pipeline request completed.");
      setStats(await getStatistics());
    } catch (e) {
      setMessage(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main>
      <p className="eyebrow">SYSTEM ADMINISTRATION</p>
      <h1>Data & ML Overview</h1>
      <p className="muted">
        {mockMode
          ? "Demo mode — no live database or pipeline metrics."
          : "Live API mode"}
      </p>
      <div className="stat-grid">
        <StatCard label="Total content" value={stats?.titles} />
        <StatCard label="Profiles" value={stats?.profiles} />
        <StatCard
          label="Stored recommendations"
          value={stats?.recommendations}
        />
        <StatCard label="Stored catalog coverage (%)" value={stats?.coverage} />
      </div>
      <section className="panel">
        <h2>Data pipeline</h2>
        <p>Status: {stats?.pipelineStatus || "Unknown"}</p>
        <p>Last trained: {stats?.lastTrained || "Unavailable"}</p>
        <button
          className="primary"
          disabled={!pipelineEnabled || busy}
          onClick={run}
        >
          {busy ? "Running…" : "Run pipeline"}
        </button>
        <p role="status">{message}</p>
      </section>
    </main>
  );
}
