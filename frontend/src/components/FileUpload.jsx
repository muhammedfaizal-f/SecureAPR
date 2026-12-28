import { useRef, useState } from "react";
import "./FileUpload.css";

const MAX_MB = 5;

export default function FileUpload({ onFile }) {
  const inputRef = useRef();
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);

  const validate = (f) => {
    const name = f.name.toLowerCase();
    if (!name.endsWith(".py") && !name.endsWith(".zip")) return "Only .py or .zip files are allowed.";
    if (f.size > MAX_MB * 1024 * 1024) return `File too large (max ${MAX_MB} MB).`;
    return "";
  };

  const handle = (f) => {
    if (!f) return;
    const err = validate(f);
    setError(err);
    if (err) { setFile(null); onFile(null); return; }
    setFile(f);
    onFile(f);
  };

  return (
    <div>
      <div
        className={`nc-drop ${drag ? "drag" : ""}`}
        onClick={() => inputRef.current.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); handle(e.dataTransfer.files[0]); }}
      >
        <input ref={inputRef} type="file" accept=".py,.zip" hidden onChange={(e) => handle(e.target.files[0])} />
        {file ? (
          <p className="mb-0">{file.name} <span className="text-muted-nc">({(file.size / 1024).toFixed(1)} KB)</span></p>
        ) : (
          <p className="mb-0 text-muted-nc">Drag & drop a Python file or small project ZIP, or click to browse</p>
        )}
      </div>
      {error && <div className="text-danger small mt-2">{error}</div>}
      <div className="text-muted-nc small mt-2">Supported: .py, .zip - max {MAX_MB} MB</div>
    </div>
  );
}
