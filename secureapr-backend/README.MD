# SecureAPR: A Secure Approach to Automated Program Repair Using Large Language Models and Container Isolation

Upload a Python file or small ZIP. SecureAPR scans it, explains the issues, asks an LLM for a patch,
tests the patch in a locked-down Docker sandbox, decides pass / retry / manual review from the real
test results, and applies nothing until a human approves.

## Architecture
```mermaid
flowchart TD
    U[Developer] --> FE[React + Vite dashboard]
    FE -->|JWT, REST| API[FastAPI backend]
    API --> DB[(PostgreSQL)]
    API --> FS[(File storage: original, src, work, approved)]
    API --> ORCH[Orchestrator state machine]
    ORCH --> S[1 Code Scanner: AST + Pylint]
    S --> A[2 Bug Analysis: rules + LLM]
    A --> R[3 Code Repair: LLM patch on temp copy]
    R --> T[4 Automated Testing: Docker + Pytest]
    T --> D[5 Decision Agent: rules on real test results]
    D -->|PASS| H[Human approval]
    D -->|RETRY, max 3| R
    D -->|limit reached or no tests| M[Manual review]
    H --> OUT[approved folder + fixed ZIP]
```

## Requirements
Python 3.11+, Node 18+, PostgreSQL 14+, Docker Desktop, an Anthropic API key.

## Setup
1. `createdb secureapr` (or create it in pgAdmin)
2. `python -m venv venv`, activate it, then `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in the values
4. `docker build -t secureapr-sandbox ./sandbox`
5. `uvicorn app.main:app --reload --reload-dir app --port 8000`
6. Frontend: `cd secureapr-frontend && npm install && npm run dev` (http://localhost:5173)

## Tests and evaluation
- `pytest tests -q` runs the decision logic and security tests
- `python benchmark/run_benchmark.py --cleanup` runs the benchmark cases through the real API
- The Sandbox page has a 6-check isolation self-test

## Security design
- Uploaded code and tests run only in a disposable container: non-root, network off, read-only root FS,
  no capabilities, CPU/memory/PID/time limits, code mounted read-only, no environment variables
- Uploads: type and size limits, Zip Slip / symlink / ZIP-bomb checks, per-user storage
- LLM output is untrusted: it must parse, must not add risky imports or calls, and is applied only to a copy
- The original files are never modified; patches need human approval
- Passwords hashed with bcrypt, JWT auth, per-user ownership checks, rate limiting, CORS limited to the frontend

## Limitations
- Python only; static analysis covers selected categories and cannot find every logical bug
- Passing tests does not prove a program is bug-free
- Source code and issue text are sent to the Anthropic API
- Docker isolation shares the host kernel (not a full VM), and the backend needs Docker access
- Rate limiter and pipeline lock are in-memory (single process)