import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/axios";
import StatusBadge from "../components/StatusBadge";

export default function Dashboard() {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const { data } = await api.get("/projects");
      setProjects(data);
    } catch {
      setError("Could not load projects");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const remove = async (id) => {
    if (!window.confirm("Delete this project?")) return;
    await api.delete(`/projects/${id}`);
    setProjects((prev) => prev.filter((p) => p.id !== id));
  };

    const count = (...s) => projects.filter((p) => s.includes(p.status)).length;
  const stat = (label, value) => (
    <div className="col-md-3 col-6">
      <div className="nc-card text-center">
        <div className="fs-2 fw-bold">{value}</div>
        <div className="text-muted-nc small">{label}</div>
      </div>
    </div>
  );

  return (
    <div className="container py-4">
      <div className="d-flex justify-content-between align-items-center mb-4">
        <h3 className="mb-0">Dashboard</h3>
        <Link to="/projects/new" className="btn btn-nc">+ New Project</Link>
      </div>

        {!loading && projects.length > 0 && (
        <div className="row g-3 mb-4">
          {stat("Projects", projects.length)}
          {stat("Awaiting approval", count("Passed"))}
          {stat("Approved", count("Approved"))}
          {stat("Needs attention", count("Retry", "Manual Review"))}
        </div>
      )}

      {loading && <p className="text-muted-nc">Loading...</p>}
      {error && <p className="text-danger">{error}</p>}
      {!loading && !error && projects.length === 0 && (
        <div className="nc-card text-center text-muted-nc">No projects yet. Upload your first one.</div>
      )}

      <div className="row g-3">
        {projects.map((p) => (
          <div className="col-md-4" key={p.id}>
            <div className="nc-card h-100">
              <div className="d-flex justify-content-between mb-2">
                <Link to={`/projects/${p.id}`}><h5 className="mb-0 text-white">{p.project_name}</h5></Link>
                <StatusBadge status={p.status} />
              </div>
              <div className="text-muted-nc small mb-3">
                {p.language} - {p.file_count} file(s) - {p.bug_count} issue(s) - {new Date(p.created_at).toLocaleDateString()}
              </div>
              <button className="btn btn-sm btn-outline-danger" onClick={() => remove(p.id)}>Delete</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}