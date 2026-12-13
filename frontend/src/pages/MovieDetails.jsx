import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import {
  getTitle,
  getRatings,
  saveRating,
  mockMode,
  writesEnabled,
} from "../services/api";

import { useProfile } from "../context/useProfile";

import RatingStars from "../components/RatingStars";
import Poster from "../components/Poster";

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
        </div>
      </div>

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
