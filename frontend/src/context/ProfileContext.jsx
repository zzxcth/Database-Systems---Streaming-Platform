import { useState } from "react";
import { ProfileContext } from "./profile-context";
import { setActiveProfile } from "../services/api";

export function ProfileProvider({ children, initialProfile = null }) {
  const [profile, setProfile] = useState(initialProfile);

  async function selectProfile(next) {
    const result = await setActiveProfile(next?.id ?? null);
    setProfile(result.profile);
  }

  return (
    <ProfileContext.Provider value={{ profile, selectProfile }}>
      {children}
    </ProfileContext.Provider>
  );
}
