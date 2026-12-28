import "./DiffViewer.css";

// Simple side-by-side diff using a line-level LCS.
function diffLines(a, b) {
  const x = a.split("\n"), y = b.split("\n");
  const dp = Array.from({ length: x.length + 1 }, () => Array(y.length + 1).fill(0));
  for (let i = x.length - 1; i >= 0; i--)
    for (let j = y.length - 1; j >= 0; j--)
      dp[i][j] = x[i] === y[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const rows = [];
  let i = 0, j = 0;
  while (i < x.length && j < y.length) {
    if (x[i] === y[j]) { rows.push({ l: x[i], r: y[j], t: "same" }); i++; j++; }
    else if (dp[i + 1][j] >= dp[i][j + 1]) { rows.push({ l: x[i], r: "", t: "del" }); i++; }
    else { rows.push({ l: "", r: y[j], t: "add" }); j++; }
  }
  while (i < x.length) rows.push({ l: x[i++], r: "", t: "del" });
  while (j < y.length) rows.push({ l: "", r: y[j++], t: "add" });
  return rows;
}

export default function DiffViewer({ original, patched }) {
  const rows = diffLines(original, patched);
  return (
    <div className="nc-diff">
      <div className="nc-diff-head"><span>Original</span><span>Proposed patch</span></div>
      {rows.map((r, i) => (
        <div key={i} className="nc-diff-row">
          <pre className={r.t === "del" ? "del" : ""}>{r.l || " "}</pre>
          <pre className={r.t === "add" ? "add" : ""}>{r.r || " "}</pre>
        </div>
      ))}
    </div>
  );
}
