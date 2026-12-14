import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";

import {
  getTitle,
  getRatings,
  getRecommendations,
  saveFeedback,
  saveRating,
  mockMode,
  writesEnabled,
} from "../services/api";

import { useProfile } from "../context/useProfile";

import RatingStars from "../components/RatingStars";
import Poster from "../components/Poster";
import WatchProgress from "../components/WatchProgress";

// ==========================
// Movie Details Entry
// ==========================

export default function MovieDetails() {
  const { id } = useParams();
  const { profile } = useProfile();

  if (!profile) {
    return <main>Please select a profile.</main>;
  }

  return (
    <MovieDetailsContent
      key={`${profile.id}-${id}`}
      id={id}
      profileId={profile.id}
    />
  );
}

// ==========================
// Movie Details Content
// ==========================

function MovieDetailsContent({ id, profileId }) {
  const navigate = useNavigate();
  const [recommendationId, setRecommendationId] = useState(null);
  const [feedbackBusy, setFeedbackBusy] = useState(false);
  const [feedbackError, setFeedbackError] = useState("");
  const [movie, setMovie] = useState(null);
  const [rating, setRating] = useState(0);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Load movie details and ratings

  useEffect(() => {
    let active = true;

    Promise.all([getTitle(id), getRatings(profileId)])
      .then(([m, ratings]) => {
        if (!active) return;

        if (!m) {
          setError("Title not found");
          return;
        }

        setMovie(m);

        const existingRating = ratings.find(
          (r) => String(r.title_id) === String(id),
        );

        setRating(Number(existingRating?.rating ?? 0));
      })

      .catch((e) => {
        if (active) {
          setError(e.message);
        }
      });

    return () => {
      active = false;
    };
  }, [id, profileId]);

  // Look up the active recommendation for this profile and title.
  // Do not block movie details if recommendation retrieval fails.
  useEffect(() => {
    let active = true;
    getRecommendations(profileId)
      .then((rows) => {
        if (active) {
          const rec = rows.find((row) => String(row.id) === String(id));
          setRecommendationId(rec?.recommendation_id ?? null);
        }
      })
      .catch(() => {
        if (active) setRecommendationId(null);
      });
    return () => { active = false; };
  }, [id, profileId]);

  async function dismissRecommendation() {
    if (recommendationId == null || feedbackBusy) return;
    setFeedbackBusy(true);
    setFeedbackError("");
    try {
      await saveFeedback(profileId, recommendationId, "Dismiss");
      navigate("/home", { replace: true });
    } catch (e) {
      setFeedbackError(e.message);
    } finally {
      setFeedbackBusy(false);
    }
  }

  // Save rating

  async function submit() {
    if (!writesEnabled || !movie || !rating || busy) {
      return;
    }

    setBusy(true);
    setMessage("");

    try {
      await saveRating(profileId, movie.id, rating);

      setMessage(mockMode ? "Rating saved locally (demo)." : "Rating saved.");
    } catch (e) {
      setMessage(`Unable to save: ${e.message}`);
    } finally {
      setBusy(false);
    }
  }

  // Error state

  if (error) {
    return <main role="alert">{error}</main>;
  }

  // Loading state

  if (!movie) {
    return <main>Loading...</main>;
  }

  // Movie details page

  return (
    <main>
      <div className="hero movie-details-hero">
        <div className="detail-poster">
          <Poster key={movie.id} movie={movie} />
        </div>

        <div className="detail-info">
          <p className="eyebrow">
            {movie.content_type || "Content"} · {movie.genre || "Unclassified"}
          </p>

          <h1>{movie.title}</h1>

          <div className="movie-metadata">
            {movie.year && <span>{movie.year}</span>}

            {movie.age_rating && <span>{movie.age_rating}</span>}

            {movie.duration && <span>{movie.duration} min</span>}
          </div>

          <p>{movie.description || "No description available."}</p>

          {recommendationId != null && (
            <div className="watch-actions">
              <button
                className="secondary"
                disabled={feedbackBusy}
                onClick={dismissRecommendation}
              >
                {feedbackBusy ? "Saving..." : "Not interested"}
              </button>
              {feedbackError && <p role="alert">{feedbackError}</p>}
            </div>
          )}
        </div>
      </div>

      <WatchProgress movie={movie} profileId={profileId} recommendationId={recommendationId} />

      {/* Rating Section */}

      <section className="panel">
        <h2>Your rating</h2>

        {writesEnabled ? (
          <RatingStars value={rating} onChange={setRating} />
        ) : (
          <p>
            Stored rating: {rating || "Not rated"}
            {" · "}
            Editing pending ORM integration.
          </p>
        )}

        <button
          className="primary"
          disabled={!writesEnabled || !rating || busy}
          onClick={submit}
        >
          {busy ? "Saving..." : "Save rating"}
        </button>

        <p role="status">{message}</p>
      </section>
    </main>
  );
}
