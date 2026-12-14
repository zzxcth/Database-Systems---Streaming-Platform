import { Link } from "react-router-dom";
import Poster from "./Poster";

export default function MovieCard({ movie, onFeedback, busy = false }) {
  const content = (
    <>
      <Poster key={movie.id} movie={movie} />
      <h3>{movie.title}</h3>
      <p>
        {movie.content_type || ""} {movie.year || ""} · {movie.genre}
      </p>
      {movie.score != null && (
        <span className="score">Score {Number(movie.score).toFixed(2)}</span>
      )}
    </>
  );
  if (onFeedback && movie.recommendation_id != null)
    return (
      <div className="movie-card">
        <Link
          className="recommendation-card-button"
          to={`/movie/${movie.id}`}
          state={{ recommendationId: movie.recommendation_id }}
          aria-disabled={busy}
          onClick={(e) => {
            if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
            e.preventDefault();
            if (!busy) onFeedback(movie);
          }}
        >
          {content}
        </Link>
      </div>
    );
  return (
    <Link className="movie-card" to={`/movie/${movie.id}`}>
      {content}
    </Link>
  );
}
