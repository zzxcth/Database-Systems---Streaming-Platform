import { useState } from "react";
import { ProfileContext } from "./profile-context";

export function ProfileProvider({ children }) {
  const [profile, selectProfile] = useState(null);

  return (
    <ProfileContext.Provider
      value={{
        profile,
        selectProfile,
      }}
    >
      {children}
    </ProfileContext.Provider>
  );
}
