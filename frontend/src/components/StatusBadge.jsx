const colors = {
  Uploaded: "info", Scanning: "primary", Scanned: "warning", Clean: "success", Analyzed: "info",
  Patched: "primary", Tested: "info", Passed: "primary", Approved: "success", Retry: "warning",
  "Manual Review": "danger", Running: "primary", Failed: "danger",
};

export default function StatusBadge({ status }) {
  return <span className={`badge text-bg-${colors[status] || "secondary"}`}>{status}</span>;
}