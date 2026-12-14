import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { getTitles, getRecommendations, saveFeedback } from "../services/api";

import { useProfile } from "../context/useProfile";

import MovieRow from "../components/MovieRow";
import Poster from "../components/Poster";

export default function Home() {
  const { profile } = useProfile();

  if (!profile) {
    return <main>Please select a profile.</main>;
  }

  return <HomeContent key={profile.id} profile={profile} />;
}

function HomeContent({ profile }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [feedbackError, setFeedbackError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;

    Promise.all([getTitles(), getRecommendations(profile.id)])
      .then(([titles, recs]) => {
        if (active) {
          setData({ titles, recs });
        }
      })
      .catch((e) => {
        if (active) {
          setError(e.message);
        }
      });

    return () => {
      active = false;
    };
  }, [profile.id]);

  if (error) {
    return <main role="alert">{error}</main>;
  }

  if (!data) {
    return <main>Loading...</main>;
  }

  const featured = data.recs[0] || data.titles[0];

  async function feedback(movie) {
    if (busy) return;
    setBusy(true); setFeedbackError("");
    try {
      await saveFeedback(profile.id, movie.recommendation_id, "Click");
      navigate(`/movie/${movie.id}`, {state: {recommendationId: movie.recommendation_id}});
    } catch (e) { setFeedbackError(e.message); }
    finally { setBusy(false); }
  }

  return (
    <main>
      {/* Featured Recommendation */}

      <div className="hero featured-hero">
        <div className="featured-info">
          <p className="eyebrow">
            {data.recs.length
              ? `SELECTED FOR ${profile.name}`
              : "EXPLORE STREAMLY"}
          </p>

          <h1>{featured?.title || "Welcome to Streamly"}</h1>

          {featured && (
            <div className="movie-metadata">
              {featured.content_type && <span>{featured.content_type}</span>}

              {featured.year && <span>{featured.year}</span>}

              {featured.age_rating && <span>{featured.age_rating}</span>}

              {featured.duration && <span>{featured.duration} min</span>}
            </div>
          )}

          <p className="featured-genre">{featured?.genre}</p>

          <p className="featured-description">
            {featured?.description || "Discover your next favorite story."}
          </p>

          {featured?.score != null && (
            <p className="featured-score">
              Recommendation Score: {Number(featured.score).toFixed(2)}
            </p>
          )}

          {featured && (featured.recommendation_id != null ? <div className="watch-actions">
            <button className="primary" disabled={busy} onClick={() => feedback(featured)}>View details</button>
          </div> : <Link className="primary" to={`/movie/${featured.id}`}>View details</Link>)}
        </div>

        {featured && (
          <div className="featured-poster">
            <Poster key={featured.id} movie={featured} />
          </div>
        )}
      </div>

      {/* Personalized Recommendations */}

      {feedbackError && <p role="alert">{feedbackError}</p>}
      <MovieRow title="Recommended for you" movies={data.recs} onFeedback={feedback} busy={busy} />

      {/* Full Catalog */}

      <MovieRow title="Explore the catalog" movies={data.titles} />
    </main>
  );
}
