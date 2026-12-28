import "./AgentStatus.css";

export default function AgentStatus({ agents }) {
  return (
    <div className="nc-agents">
      {agents.map((a, i) => (
        <div key={a.name} className={`nc-agent ${a.state}`}>
          <div className="dot">{a.state === "done" ? "✓" : i + 1}</div>
          <div>
            <div className="fw-semibold">{a.name}</div>
            <div className="small text-muted-nc">{a.info}</div>
          </div>
        </div>
      ))}
    </div>
  );
}
