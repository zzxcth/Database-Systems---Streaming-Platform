import { useEffect, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { getProfiles } from "../services/api";
import { useProfile } from "../context/useProfile";
export default function ProfileSelection() {
  const [profiles, setProfiles] = useState(null);
  const [error, setError] = useState("");
  const { selectProfile } = useProfile();
  const navigate = useNavigate();
  useEffect(() => {
    let active = true;
    getProfiles()
      .then((p) => {
        if (active) setProfiles(p);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, []);
  return (
    <main className="profile-page">
      <h1>Who's watching?</h1>
      <p className="muted">Choose a profile from your account.</p>
      {error ? (
        <p role="alert">{error}</p>
      ) : !profiles ? (
        <p>Loading…</p>
      ) : !profiles.length ? (
        <p>No profiles found for this account.</p>
      ) : (
        <div className="profile-grid">
          {profiles.map((p) => (
            <button
              key={p.id}
              onClick={() => {
                selectProfile(p);
                navigate("/home");
              }}
            >
              <div
                className="avatar"
                style={{
                  background: "var(--primary)",
                }}
              >
                {p.name?.[0]}
              </div>
              {p.name}
            </button>
          ))}
        </div>
      )}
      <Link className="primary" to="/profiles/new" style={{ marginTop: 24 }}>
        + Add Profile
      </Link>
    </main>
  );
}
