import {Link} from 'react-router-dom';
import {Film} from 'lucide-react';
export default function MovieCard({movie}){return <Link className="movie-card" to={`/movie/${movie.id}`}><div className="poster" style={{background:`linear-gradient(150deg,${movie.color || '#45415c'},#171722)`}}>{movie.poster_url?<img src={movie.poster_url} alt={movie.title}/>:<><Film size={32}/><strong>{movie.title}</strong></>}</div><h3>{movie.title}</h3><p>{movie.content_type || ""} {movie.year || ""} · {movie.genre}</p>{movie.score!=null&&<span className="score">Score {Number(movie.score).toFixed(2)}</span>}</Link>}
