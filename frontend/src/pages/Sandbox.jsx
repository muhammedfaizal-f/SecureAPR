import { useEffect, useState } from "react";
import api from "../api/axios";

export default function Sandbox() {
  const [status, setStatus] = useState(null);
  const [checks, setChecks] = useState([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/sandbox/status").then((r) => setStatus(r.data)).catch(() => setError("Could not reach backend"));
  }, []);

  const run = async () => {
    setRunning(true);
    setError("");
    setChecks([]);
    try {
      const { data } = await api.post("/sandbox/selftest");
      setChecks(data.checks);
    } catch (err) {
      const d = err.response?.data?.detail;
      setError(typeof d === "string" ? d : "Self-test failed");
    } finally {
      setRunning(false);
    }
  };

  const ready = status?.docker_available && status?.image_ready;

  return (
    <div className="container py-4" style={{ maxWidth: 800 }}>
      <h3 className="mb-4">Sandbox</h3>
      <div className="nc-card mb-3">
        <div className="d-flex justify-content-between align-items-center">
          <div>
            <div>{status ? status.detail : "Checking Docker..."}</div>
            <div className="small text-muted-nc">
              Non-root, network off, read-only filesystem, CPU/memory/time limits, destroyed after every run.
            </div>
          </div>
          <button className="btn btn-nc" onClick={run} disabled={!ready || running}>
            {running ? "Testing (about 30s)..." : "Run security self-test"}
          </button>
        </div>
        {error && <div className="text-danger small mt-3">{error}</div>}
      </div>

      {checks.length > 0 && (
        <div className="nc-card">
          {checks.map((c) => (
            <div key={c.name} className="d-flex justify-content-between border-bottom py-2" style={{ borderColor: "var(--nc-border)" }}>
              <div>
                <span className={c.passed ? "text-success" : "text-danger"}>{c.passed ? "✓" : "✗"}</span> {c.name}
                {!c.passed && <div className="small text-muted-nc">{c.detail}</div>}
              </div>
              <span className="small text-muted-nc">{c.duration_s}s</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}