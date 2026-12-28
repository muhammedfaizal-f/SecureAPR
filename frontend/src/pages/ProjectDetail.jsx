import { Fragment, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import api from "../api/axios";
import StatusBadge from "../components/StatusBadge";
import DiffViewer from "../components/DiffViewer";
import TestResults from "../components/TestResults";

const sev = { High: "danger", Medium: "warning", Low: "secondary" };

const dec = {
  pass: { label: "PASS", c: "success" },
  retry: { label: "RETRY", c: "warning" },
  manual_review: { label: "MANUAL REVIEW", c: "danger" },
};

const attemptBadge = (s) =>
  s === "Proposed" ? "success" : s === "NoChange" || s === "Skipped" ? "secondary" : "danger";

const errText = (err, fallback) => {
  const d = err.response?.data?.detail;
  return typeof d === "string" ? d : fallback;
};

export default function ProjectDetail() {
  const { id } = useParams();
  const fileRef = useRef();

  const [project, setProject] = useState(null);
  const [bugs, setBugs] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [tests, setTests] = useState([]);
  const [warnings, setWarnings] = useState([]);
  const [steps, setSteps] = useState([]);
  const [comment, setComment] = useState({});
  const [error, setError] = useState("");

  const [scanning, setScanning] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [repairing, setRepairing] = useState(false);
  const [running, setRunning] = useState(false);
  const [testing, setTesting] = useState(null);

  const busy = scanning || analyzing || repairing || running || testing !== null;

  const load = async () => {
    try {
      const [p, b, a, t] = await Promise.all([
        api.get(`/projects/${id}`),
        api.get(`/projects/${id}/bugs`),
        api.get(`/projects/${id}/attempts`),
        api.get(`/projects/${id}/test-results`),
      ]);
      setProject(p.data);
      setBugs(b.data);
      setAttempts(a.data);
      setTests(t.data);
    } catch {
      setError("Project not found");
    }
  };

  useEffect(() => {
    load();
  }, [id]);

  const rescan = async () => {
    setScanning(true);
    setWarnings([]);
    try {
      const { data } = await api.post(`/projects/${id}/scan`);
      setWarnings(data.warnings);
      await load();
    } catch (err) {
      setWarnings([errText(err, "Scan failed")]);
    } finally {
      setScanning(false);
    }
  };

  const analyze = async () => {
    setAnalyzing(true);
    setWarnings([]);
    try {
      const { data } = await api.post(`/projects/${id}/analyze`);
      setWarnings(data.warnings);
      await load();
    } catch (err) {
      setWarnings([errText(err, "Analysis failed")]);
    } finally {
      setAnalyzing(false);
    }
  };

  const repair = async () => {
    setRepairing(true);
    setWarnings([]);
    try {
      await api.post(`/projects/${id}/repair`);
      await load();
    } catch (err) {
      setWarnings([errText(err, "Repair failed")]);
    } finally {
      setRepairing(false);
    }
  };

  const runTests = async (attemptId) => {
    setTesting(attemptId);
    setWarnings([]);
    try {
      await api.post(`/projects/${id}/attempts/${attemptId}/test`);
      await load();
    } catch (err) {
      setWarnings([errText(err, "Test run failed")]);
    } finally {
      setTesting(null);
    }
  };

  const uploadTests = async (e) => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    setWarnings([]);
    try {
      const fd = new FormData();
      fd.append("file", f);
      await api.post(`/projects/${id}/tests`, fd);
      await load();
    } catch (err) {
      setWarnings([errText(err, "Test upload failed")]);
    }
  };

  const decidePatch = async (attemptId, decision) => {
    setWarnings([]);
    try {
      await api.post(`/projects/${id}/attempts/${attemptId}/approval`, {
        decision,
        comment: comment[attemptId] || null,
      });
      await load();
    } catch (err) {
      setWarnings([errText(err, "Could not save decision")]);
    }
  };

  const download = async () => {
    try {
      const res = await api.get(`/projects/${id}/download`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${project.project_name}_fixed.zip`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setWarnings(["Download failed"]);
    }
  };

  const runPipeline = async () => {
    setRunning(true);
    setWarnings([]);
    setSteps([]);
    try {
      const { data } = await api.post(`/projects/${id}/run`);
      setSteps(data.steps);
      await load();
    } catch (err) {
      setWarnings([errText(err, "Pipeline failed")]);
    } finally {
      setRunning(false);
    }
  };

  if (error) return <div className="container py-4 text-danger">{error}</div>;
  if (!project) return <div className="container py-4 text-muted-nc">Loading...</div>;

  return (
    <div className="container py-4">
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
        <h3 className="mb-0">
          {project.project_name} <StatusBadge status={project.status} />
        </h3>
        <div className="d-flex flex-wrap gap-2">
          <button className="btn btn-nc" onClick={runPipeline} disabled={busy}>
            {running ? "Running pipeline (can take a few minutes)..." : "Run full pipeline"}
          </button>
          <button className="btn btn-outline-light" onClick={rescan} disabled={busy}>
            {scanning ? "Scanning..." : "Re-scan"}
          </button>
          <button className="btn btn-outline-light" onClick={analyze} disabled={busy || bugs.length === 0}>
            {analyzing ? "Analyzing..." : "Analyze with AI"}
          </button>
          <button className="btn btn-success" onClick={repair} disabled={busy || bugs.length === 0}>
            {repairing ? "Generating fix..." : "Generate fix"}
          </button>
          {attempts.some((a) => a.approval === "approved") && (
            <button className="btn btn-outline-success" onClick={download}>
              Download fixed ZIP
            </button>
          )}
        </div>
      </div>

      {warnings.map((w) => (
        <div key={w} className="alert alert-warning py-2 small">{w}</div>
      ))}

      {steps.length > 0 && (
        <div className="nc-card mb-3">
          <h5 className="mb-2">Pipeline run</h5>
          {steps.map((s, i) => (
            <div key={i} className="small">
              <strong>{s.state}</strong> {s.detail}
            </div>
          ))}
        </div>
      )}

      <div className="nc-card mb-3">
        <div className="d-flex justify-content-between align-items-center mb-2">
          <h5 className="mb-0">Files</h5>
          <button className="btn btn-sm btn-outline-light" onClick={() => fileRef.current.click()}>
            Add test file
          </button>
          <input ref={fileRef} type="file" accept=".py" hidden onChange={uploadTests} />
        </div>
        {project.files.map((f) => (
          <div key={f.id} className="small">
            {f.original_filename}{" "}
            <span className="text-muted-nc">
              ({(f.size_bytes / 1024).toFixed(1)} KB, SHA-256 {f.checksum.slice(0, 12)}...)
            </span>
          </div>
        ))}
      </div>

      <div className="nc-card mb-3">
        <h5 className="mb-3">Detected issues ({bugs.length})</h5>
        {bugs.length === 0 ? (
          <div className="text-muted-nc">
            No issues found in the supported categories. This does not prove the code is bug-free.
          </div>
        ) : (
          <div className="table-responsive">
            <table className="table table-sm align-middle">
              <thead>
                <tr><th>File</th><th>Line</th><th>Type</th><th>Severity</th><th>Description</th><th>Source</th></tr>
              </thead>
              <tbody>
                {bugs.map((b) => (
                  <Fragment key={b.id}>
                    <tr>
                      <td>{b.file_name}</td>
                      <td>{b.line_number}</td>
                      <td>{b.category}</td>
                      <td><span className={`badge text-bg-${sev[b.severity]}`}>{b.severity}</span></td>
                      <td>
                        {b.description} {b.rule && <span className="text-muted-nc small">({b.rule})</span>}
                      </td>
                      <td className="text-muted-nc small">{b.source}</td>
                    </tr>
                    {b.explanation && (
                      <tr>
                        <td colSpan={6} className="small" style={{ background: "rgba(108,92,231,0.07)" }}>
                          <div><strong>Why:</strong> {b.explanation}</div>
                          <div>
                            <strong>Root cause:</strong> {b.root_cause}
                            <span className="text-muted-nc"> ({b.analysis_source === "llm" ? "AI" : "rules"})</span>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {attempts.length > 0 && (
        <div>
          <h5 className="mb-3">Proposed fixes</h5>
          {attempts.map((a) => (
            <div className="nc-card mb-3" key={a.id}>
              <div className="d-flex justify-content-between align-items-center mb-2">
                <div>
                  <strong>{a.file_name}</strong>
                  <span className="text-muted-nc small"> - attempt {a.attempt_number}</span>
                </div>
                <span className={`badge text-bg-${attemptBadge(a.status)}`}>{a.status}</span>
              </div>

              {a.summary && <p className="small mb-2">{a.summary}</p>}
              {a.note && <p className="small text-warning mb-2">{a.note}</p>}

              {a.decision && (
                <div className={`small p-2 rounded mb-2 border border-${dec[a.decision].c}`}>
                  <strong>{dec[a.decision].label}</strong>: {a.decision_reason}
                </div>
              )}

              {a.decision === "pass" && !a.approval && (
                <div className="p-2 mb-2 rounded" style={{ background: "rgba(108,92,231,0.1)" }}>
                  <div className="small mb-2">Review the diff. Your original file is not changed either way.</div>
                  <input
                    className="form-control form-control-sm mb-2"
                    maxLength={500}
                    placeholder="Optional comment (used as feedback if you reject)"
                    value={comment[a.id] || ""}
                    onChange={(e) => setComment({ ...comment, [a.id]: e.target.value })}
                  />
                  <button className="btn btn-sm btn-success me-2" onClick={() => decidePatch(a.id, "approved")}>
                    Approve patch
                  </button>
                  <button className="btn btn-sm btn-outline-danger" onClick={() => decidePatch(a.id, "rejected")}>
                    Reject
                  </button>
                </div>
              )}

              {a.approval && (
                <div className={`small mb-2 text-${a.approval === "approved" ? "success" : "danger"}`}>
                  {a.approval === "approved" ? "Approved by you. Saved to the approved folder." : "Rejected by you."}
                  {a.approval_comment && ` Comment: ${a.approval_comment}`}
                </div>
              )}

              {a.status === "Proposed" && (
                <>
                  <DiffViewer original={a.original_code} patched={a.patched_code} />
                  <div className="small text-muted-nc mt-2">
                    AI-generated and untrusted. Not applied to your original file.
                  </div>
                  <div className="mt-3">
                    <button className="btn btn-sm btn-nc" onClick={() => runTests(a.id)} disabled={busy}>
                      {testing === a.id ? "Running in sandbox..." : "Run tests in sandbox"}
                    </button>
                    <TestResults runs={tests.filter((t) => t.repair_attempt_id === a.id)} />
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}