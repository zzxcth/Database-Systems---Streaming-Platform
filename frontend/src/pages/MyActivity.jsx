import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getRatings } from "../services/api";
import { useProfile } from "../context/useProfile";
import Poster from "../components/Poster";
import { Star } from "lucide-react";

export default function MyActivity() {
  const { profile } = useProfile();

  const [ratings, setRatings] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getRatings(profile.id)
      .then(setRatings)
      .catch((e) => setError(e.message));
  }, [profile.id]);

  return (
    <main>
      <h1>My Activity</h1>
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
