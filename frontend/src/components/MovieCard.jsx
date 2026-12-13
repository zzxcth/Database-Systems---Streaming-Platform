import { Link } from "react-router-dom";
import Poster from "./Poster";

export default function MovieCard({ movie }) {
  return (
    <Link className="movie-card" to={`/movie/${movie.id}`}>
      <Poster key={movie.id} movie={movie} />

      <h3>{movie.title}</h3>

      <p>
        {movie.content_type || ""} {movie.year || ""} · {movie.genre}
      </p>

      {movie.score != null && (
        <span className="score">Score {Number(movie.score).toFixed(2)}</span>
      )}
    </Link>
  );
}
