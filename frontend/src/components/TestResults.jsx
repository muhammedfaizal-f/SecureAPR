const label = { passed: "All passed", failed: "Failures", no_tests: "No tests found", error: "Error", timeout: "Timed out" };
const color = { passed: "success", failed: "danger", no_tests: "secondary", error: "danger", timeout: "warning" };
const kindLabel = { baseline: "Before (original)", patched: "After (patched copy)" };

export default function TestResults({ runs }) {
  if (!runs.length) return null;
  const ordered = ["baseline", "patched"].map((k) => runs.find((r) => r.kind === k)).filter(Boolean);
  return (
    <div className="mt-3">
      <div className="table-responsive">
        <table className="table table-sm align-middle mb-2">
          <thead><tr><th>Version</th><th>Result</th><th>Total</th><th>Passed</th><th>Failed</th><th>Errors</th><th>Time</th></tr></thead>
          <tbody>
            {ordered.map((r) => (
              <tr key={r.id}>
                <td>{kindLabel[r.kind]}</td>
                <td><span className={`badge text-bg-${color[r.outcome]}`}>{label[r.outcome]}</span></td>
                <td>{r.total_tests}</td>
                <td className="text-success">{r.passed_tests}</td>
                <td className="text-danger">{r.failed_tests}</td>
                <td>{r.error_tests}</td>
                <td>{r.duration_s}s</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {ordered.some((r) => r.outcome === "no_tests") && (
        <div className="small text-warning mb-2">No tests were found, so this patch cannot be validated. Add a test_*.py file and run again.</div>
      )}
      {ordered.map((r) => (
        <details key={r.id} className="small mb-1">
          <summary className="text-muted-nc">Log: {kindLabel[r.kind]}</summary>
          <pre className="p-2 mt-1" style={{ background: "#10142a", maxHeight: 250, overflow: "auto" }}>{r.log}</pre>
        </details>
      ))}
      <div className="small text-muted-nc">Passing tests does not prove the program is bug-free.</div>
    </div>
  );
}