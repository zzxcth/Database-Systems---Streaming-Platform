import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { useProfile } from "../context/useProfile";
export default function Navbar() {
  const { account, signOut } = useAuth();
  const { profile, selectProfile } = useProfile();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const admin = account?.role === "admin";
  async function leave() {
    try {
      await signOut();
      navigate("/login", { replace: true });
    } catch (e) {
      setError(e.message);
    }
  }
  async function switchProfile() {
    setError("");
    try {
      await selectProfile(null);
      navigate("/profiles");
    } catch (e) {
      setError(e.message);
    }
  }
  return (
    <header className="nav">
      <NavLink className="brand" to={admin ? "/admin" : "/home"}>
        STREAMLY<span>.</span>
      </NavLink>
      <nav>
        {admin ? (
          <NavLink to="/admin">Admin Dashboard</NavLink>
        ) : profile ? (
          <>
            <NavLink to="/home">Home</NavLink>
            <NavLink to="/browse">Browse</NavLink>
            <NavLink to="/activity">My Activity</NavLink>
          </>
        ) : (
          <NavLink to="/profiles">Profiles</NavLink>
        )}
      </nav>
      {!admin && profile && (
        <button
          className="secondary"
          onClick={switchProfile}
        >
          {profile.name} · Switch
        </button>
      )}
      {admin && <span>Administrator</span>}
      <button className="secondary" onClick={leave}>
        Sign out
      </button>
      {error && <p role="alert">{error}</p>}
    </header>
  );
}
