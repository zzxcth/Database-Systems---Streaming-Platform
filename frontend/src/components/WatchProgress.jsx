import { useEffect, useState } from "react";
import { getWatchHistory, saveWatch, saveFeedback } from "../services/api";

export default function WatchProgress({ movie, profileId, recommendationId }) {
  const episodes = (movie.seasons || []).flatMap(s => s.episodes.map(e => ({
    ...e, season_id: s.season_id, label: `S${s.season_number ?? s.season_id} E${e.episode_number ?? e.episode_id} · ${e.title || "Episode"}`,
  })));
  const series = movie.content_type === "TV Series";
  const [selection, setSelection] = useState(0);
  const [history, setHistory] = useState(null);
  const [error, setError] = useState("");
  const episode = series ? episodes[selection] : null;
  useEffect(() => {
    let active = true;
    getWatchHistory(profileId).then(rows => { if (active) setHistory(rows); }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [profileId]);
  const existing = history?.find(w => w.content_id === movie.id && (w.season_id ?? null) === (episode?.season_id ?? null) && (w.episode_id ?? null) === (episode?.episode_id ?? null));
  return <section className="panel">
    <h2>Watch progress</h2>
    <p className="muted">Simulated viewing — no video playback. Save your progress to update your viewing history.</p>
    {series && episodes.length > 0 && <label className="watch-episode">Episode <select value={selection} onChange={e => setSelection(Number(e.target.value))}>{episodes.map((ep,i) => <option key={`${ep.season_id}-${ep.episode_id}`} value={i}>{ep.label}</option>)}</select></label>}
    {error ? <p role="alert">{error}</p> : !history ? <p>Loading watch history…</p> : series && !episode ? <p>No episodes available.</p> : <ProgressEditor key={`${movie.id}-${episode?.season_id}-${episode?.episode_id}`} movie={movie} profileId={profileId} episode={episode} existing={existing} recommendationId={recommendationId} onSaved={row => setHistory(old => [row, ...old.filter(w => w.watch_id !== row.watch_id)])} />}
  </section>;
}

function ProgressEditor({ movie, profileId, episode, existing, recommendationId, onSaved }) {
  const [progress, setProgress] = useState(Math.max(1, Math.round(existing?.progress ?? 1)));
  const [saved, setSaved] = useState(existing?.progress ?? null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function submit(value) {
    setBusy(true); setMessage("");
    try {
      const row = await saveWatch(profileId, movie.id, value, episode?.season_id ?? null, episode?.episode_id ?? null);
      onSaved(row);
      setProgress(value); setSaved(value);
      setMessage(value === 100 ? "Marked as watched." : "Watch progress saved.");
      if (value === 100 && recommendationId != null) {
        try { await saveFeedback(profileId, recommendationId, "Watch"); }
        catch (e) { setMessage(`Watch history saved; recommendation feedback failed: ${e.message}`); }
      }
    } catch (e) { setMessage(`Unable to save: ${e.message}`); }
    finally { setBusy(false); }
  }
  return <>
    <p className="muted">{saved == null ? "Not started" : saved === 100 ? "Completed" : `Saved progress: ${saved}%`}</p>
    <label className="watch-slider">Viewing progress: {progress}%<input type="range" min="1" max="100" value={progress} disabled={busy} onChange={e => setProgress(Number(e.target.value))} /></label>
    <div className="watch-actions">
      {saved == null && <button className="secondary" disabled={busy} onClick={() => submit(1)}>Start watching</button>}
      <button className="primary" disabled={busy} onClick={() => submit(progress)}>Save progress</button>
      <button className="secondary" disabled={busy} onClick={() => submit(100)}>Mark as watched</button>
    </div>
    <p role="status">{message}</p>
  </>;
}
