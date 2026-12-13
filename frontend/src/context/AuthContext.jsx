import { useEffect, useState } from "react";
import { AuthContext } from "./auth-context";

import { login, logout, getMe } from "../services/api";

export function AuthProvider({ children }) {
  const [account, setAccount] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    getMe()
      .then((data) => {
        if (active) setAccount(data);
      })
      .catch(() => {
        if (active) setAccount(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function signIn(email, password) {
    const data = await login(email, password);
    setAccount(data);
    return data;
  }

  async function signOut() {
    await logout();
    setAccount(null);
  }

  return (
    <AuthContext.Provider
      value={{
        account,
        loading,
        signIn,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
