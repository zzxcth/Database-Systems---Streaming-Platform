import MovieCard from './MovieCard';
export default function MovieRow({title, movies = [], onFeedback, busy = false}) {
  return <section><h2>{title}</h2>{movies.length ? <div className="movie-grid">{movies.map(m => <MovieCard key={m.id} movie={m} onFeedback={onFeedback} busy={busy} />)}</div> : <p className="muted">No titles available.</p>}</section>;
}
