import { useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../api/axios";
import FileUpload from "../components/FileUpload";

export default function NewProject() {
  const [name, setName] = useState("");
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("name", name);
      fd.append("file", file);
      const { data } = await api.post("/projects", fd);
      await api.post(`/projects/${data.id}/scan`);   // scan right after upload
      navigate(`/projects/${data.id}`);
    } catch (err) {
      const d = err.response?.data?.detail;
      setError(typeof d === "string" ? d : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="container py-4" style={{ maxWidth: 700 }}>
      <h3 className="mb-4">New Project</h3>
      <form className="nc-card" onSubmit={handleSubmit}>
        <label className="mb-1">Project name</label>
        <input className="form-control mb-3" required minLength={2} value={name} onChange={(e) => setName(e.target.value)} />
        <label className="mb-1">Upload code</label>
        <FileUpload onFile={setFile} />
        <div className="text-muted-nc small my-3">
          Your code runs only inside a disposable Docker sandbox (non-root, network disabled, resource limited).
        </div>
        {error && <div className="text-danger small mb-3">{error}</div>}
        <button className="btn btn-nc" disabled={!file || !name || busy}>
          {busy ? "Uploading..." : "Start analysis"}
        </button>
      </form>
    </div>
  );
}