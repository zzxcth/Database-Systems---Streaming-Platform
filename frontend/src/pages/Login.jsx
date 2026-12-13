import { useState } from "react";
import { Navigate, Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import "../styles/login.css";
export default function Login() {
  const { account, signIn, error: initialError } = useAuth();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (account)
    return (
      <Navigate
        to={account.role === "admin" ? "/admin" : "/profiles"}
        replace
      />
    );
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await signIn(email, password);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-page">
      <form className="login-card" onSubmit={submit}>
        <div className="brand">
          STREAMLY<span>.</span>
        </div>
        <h1>Welcome back.</h1>
        <p className="muted">Sign in to your Streamly account.</p>
        {location.state?.registered && (
          <p role="status">Account created. Please sign in.</p>
        )}
        <label>
          Email address
          <input
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {(error || initialError) && <p role="alert">{error || initialError}</p>}
        <button className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="muted">
          New to Streamly? <Link to="/register">Create an account</Link>
        </p>
      </form>
    </main>
  );
}
