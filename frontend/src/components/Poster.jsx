import { useState } from "react";
import { Film } from "lucide-react";

export default function Poster({ movie }) {
  const [failedId, setFailedId] = useState(null);

  const failed = failedId === movie.id;

  return (
    <div
      className="poster"
      style={{
        background: `linear-gradient(
  150deg,
  #233c65,
  #101827
)`,
      }}
    >
      {!failed ? (
        <img
          src={`/images/posters/${movie.id}.jpg`}
          alt={movie.title}
          loading="lazy"
          onError={() => setFailedId(movie.id)}
        />
      ) : (
        <>
          <Film size={32} />
          <strong>{movie.title}</strong>
        </>
      )}
    </div>
  );
}
