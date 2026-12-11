import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  Outlet,
} from "react-router-dom";
import { ProfileProvider, useProfile } from "./context/ProfileContext";
import Navbar from "./components/Navbar";
import ProfileSelection from "./pages/ProfileSelection";
import Home from "./pages/Home";
import Browse from "./pages/Browse";
import MovieDetails from "./pages/MovieDetails";
import MyActivity from "./pages/MyActivity";
import AdminDashboard from "./pages/AdminDashboard";
import { mockMode } from "./services/api";
function Layout() {
  const { profile } = useProfile();
  if (!profile) return <Navigate to="/" replace />;
  return (
    <>
      <Navbar />
      <div className="demo-banner">
        {mockMode
          ? "DEMO MODE · Sample data"
          : "LIVE DATABASE · Read-only local demo · ML integration pending"}
      </div>
      <Outlet />
    </>
  );
}
export default function App() {
  return (
    <BrowserRouter>
      <ProfileProvider>
        <Routes>
          <Route path="/" element={<ProfileSelection />} />
          <Route element={<Layout />}>
            <Route path="/home" element={<Home />} />
            <Route path="/browse" element={<Browse />} />
            <Route path="/movie/:id" element={<MovieDetails />} />
            <Route path="/activity" element={<MyActivity />} />
            <Route path="/admin" element={<AdminDashboard />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </ProfileProvider>
    </BrowserRouter>
  );
}
