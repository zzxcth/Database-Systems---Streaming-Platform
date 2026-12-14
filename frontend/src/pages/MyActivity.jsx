import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getRatings, getWatchHistory } from "../services/api";
import { useProfile } from "../context/useProfile";
import Poster from "../components/Poster";
import { Star } from "lucide-react";

export default function MyActivity() {
  const { profile } = useProfile();

  const [ratings, setRatings] = useState(null);
  const [history, setHistory] = useState(null);
  const [historyError, setHistoryError] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getRatings(profile.id).then(r => { if (active) setRatings(r); }).catch(e => { if (active) setError(e.message); });
    getWatchHistory(profile.id).then(r => { if (active) setHistory(r); }).catch(e => { if (active) setHistoryError(e.message); });
    return () => { active = false; };
  }, [profile.id]);

  return (
    <main>
      <h1>My Activity</h1>
      <h2>Watch history</h2>
      {historyError ? <p role="alert">{historyError}</p> : !history ? <p>Loading…</p> : history.length ? (
        <div className="panel">
          {history.map(w => <div className="activity" key={w.watch_id}>
            <Link className="activity-poster" to={`/movie/${w.content_id}`}><Poster movie={{id: w.content_id, title: w.title}} /></Link>
            <div className="activity-info"><Link to={`/movie/${w.content_id}`}>{w.title || `Title ${w.content_id}`}</Link><span className="muted">{w.episode_title || ""} {w.start_time?.replace("T", " ") || ""}</span></div>
            <span className="muted">{w.completed ? "Completed" : w.progress != null ? `${w.progress}%` : "Unknown"}</span>
          </div>)}
        </div>
      ) : <p>No watch history yet.</p>}
      <h2>Your ratings</h2>

      {error ? (
        <p role="alert">{error}</p>
      ) : !ratings ? (
        <p>Loading…</p>
      ) : ratings.length ? (
        <div className="panel">
          {ratings.map((r) => (
            <div className="activity" key={r.title_id}>
              <Link className="activity-poster" to={`/movie/${r.title_id}`}>
                <Poster
                  movie={{
                    id: r.title_id,
                    title: r.title,
                  }}
                />
              </Link>

              <div className="activity-info">
                <Link to={`/movie/${r.title_id}`}>
                  {r.title || `Title ${r.title_id}`}
                </Link>
                <span className="muted">Your rating</span>
              </div>

              <div className="activity-rating">
                <Star size={18} />
                <span>{r.rating ?? "Unavailable"}</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p>No ratings yet.</p>
      )}
    </main>
  );
}
