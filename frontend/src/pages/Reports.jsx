import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/axios";
import StatusBadge from "../components/StatusBadge";

export default function Reports() {
  const [rows, setRows] = useState([]);
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.get("/reports"), api.get("/reports/stats")])
      .then(([r, s]) => { setRows(r.data); setStats(s.data); })
      .catch(() => setError("Could not load reports"));
  }, []);

  const download = async (row) => {
    try {
      const res = await api.get(`/reports/${row.id}/download`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${row.project_name}_report.md`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setError("Download failed");
    }
  };

  const stat = (label, value, sub) => (
    <div className="col-md-3 col-6">
      <div className="nc-card text-center h-100">
        <div className="fs-3 fw-bold">{value ?? "-"}</div>
        <div className="text-muted-nc small">{label}</div>
        {sub && <div className="text-muted-nc" style={{ fontSize: "0.75rem" }}>{sub}</div>}
      </div>
    </div>
  );

  return (
    <div className="container py-4">
      <h3 className="mb-4">Reports & evaluation</h3>
      {error && <div className="text-danger mb-3">{error}</div>}

      {stats && (
        <>
          <div className="row g-3 mb-2">
            {stat("Projects", stats.projects)}
            {stat("Issues found", stats.issues_total,
              Object.entries(stats.issues_by_category).map(([k, v]) => `${k} ${v}`).join(" · "))}
            {stat("Patch pass rate", stats.patch_pass_rate == null ? null : `${stats.patch_pass_rate}%`,
              `${stats.patches_passed}/${stats.patches_tested} tested patches`)}
            {stat("Avg retries before pass", stats.avg_retries_before_pass)}
            {stat("Avg test time", stats.avg_test_seconds == null ? null : `${stats.avg_test_seconds}s`)}
            {stat("Avg tests per run", stats.avg_tests_per_run)}
            {stat("Approved", stats.patches_approved)}
            {stat("Rejected", stats.patches_rejected)}
          </div>
          <div className="small text-muted-nc mb-4">
            Pass rate means patches that passed the available tests. It is not a universal repair success rate.
          </div>
        </>
      )}

      <div className="nc-card">
        <div className="table-responsive">
          <table className="table align-middle mb-0">
            <thead><tr><th>Project</th><th>Date</th><th>Issues</th><th>Attempts</th><th>Approved</th><th>Status</th><th></th></tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={7} className="text-muted-nc">No projects yet.</td></tr>}
              {rows.map((p) => (
                <tr key={p.id}>
                  <td><Link to={`/projects/${p.id}`}>{p.project_name}</Link></td>
                  <td>{new Date(p.created_at).toLocaleDateString()}</td>
                  <td>{p.bug_count}</td>
                  <td>{p.attempts}</td>
                  <td>{p.approved}</td>
                  <td><StatusBadge status={p.status} /></td>
                  <td className="text-end">
                    <button className="btn btn-sm btn-outline-light" onClick={() => download(p)}>Download report</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}