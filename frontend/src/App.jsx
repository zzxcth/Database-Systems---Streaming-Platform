import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  Outlet,
} from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./context/useAuth";

import { ProfileProvider } from "./context/ProfileContext";
import { useProfile } from "./context/useProfile";
import Navbar from "./components/Navbar";
import Login from "./pages/Login";
import Register from "./pages/Register";
import CreateProfile from "./pages/CreateProfile";
import ProfileSelection from "./pages/ProfileSelection";
import Home from "./pages/Home";
import Browse from "./pages/Browse";
import MovieDetails from "./pages/MovieDetails";
import MyActivity from "./pages/MyActivity";
import AdminDashboard from "./pages/AdminDashboard";

function Guard({ role, needsProfile = false }) {
  const { account } = useAuth();
  const { profile } = useProfile();
  if (!account) return <Navigate to="/login" replace />;
  if (account.role !== role)
    return (
      <Navigate
        to={account.role === "admin" ? "/admin" : "/profiles"}
        replace
      />
    );
  if (needsProfile && !profile) return <Navigate to="/profiles" replace />;
  return (
    <>
      <Navbar />
      <Outlet />
    </>
  );
}
function AppRoutes() {
  const { account, loading } = useAuth();
  if (loading) return <main>Checking session…</main>;
  return (
    <ProfileProvider key={account?.email || "guest"} initialProfile={account?.active_profile ?? null}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route element={<Guard role="user" />}>
          <Route path="/profiles" element={<ProfileSelection />} />
          <Route path="/profiles/new" element={<CreateProfile />} />
        </Route>
        <Route element={<Guard role="user" needsProfile />}>
          <Route path="/home" element={<Home />} />
          <Route path="/browse" element={<Browse />} />
          <Route path="/movie/:id" element={<MovieDetails />} />
          <Route path="/activity" element={<MyActivity />} />
        </Route>
        <Route element={<Guard role="admin" />}>
          <Route path="/admin" element={<AdminDashboard />} />
        </Route>
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </ProfileProvider>
  );
}
export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
