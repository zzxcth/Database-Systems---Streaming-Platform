import { mockMode } from '../services/api';
const storageKey = mockMode ? 'streamly-profile-demo-v2' : 'streamly-profile-live-v2';
import { createContext, useContext, useState } from 'react';
const ProfileContext=createContext(null);
export function ProfileProvider({children}){
 const [profile,setProfile]=useState(()=>{try{return JSON.parse(sessionStorage.getItem(storageKey));}catch{return null;}});
 function selectProfile(value){setProfile(value);if(value)sessionStorage.setItem(storageKey,JSON.stringify(value));else sessionStorage.removeItem(storageKey);}
 return <ProfileContext.Provider value={{profile,selectProfile}}>{children}</ProfileContext.Provider>;
}
export const useProfile=()=>useContext(ProfileContext);
