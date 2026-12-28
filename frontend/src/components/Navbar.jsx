import { NavLink, useNavigate } from "react-router-dom";
import "./Navbar.css";

export default function Navbar() {
  const navigate = useNavigate();
  const user = JSON.parse(localStorage.getItem("user") || "{}");

  const logout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    navigate("/login");
  };

  return (
    <nav className="nc-nav">
      <div className="container d-flex align-items-center justify-content-between">
        <span className="nc-brand">Secure<span>APR</span></span>
        <div className="d-flex align-items-center gap-4">
          <NavLink to="/dashboard">Dashboard</NavLink>
          <NavLink to="/projects/new">New Project</NavLink>
          <NavLink to="/reports">Reports</NavLink>
          <NavLink to="/sandbox">Sandbox</NavLink>
          <span className="text-muted-nc small">{user.name || "Developer"}</span>
          <button className="btn btn-sm btn-outline-light" onClick={logout}>Logout</button>
        </div>
      </div>
    </nav>
  );
}
