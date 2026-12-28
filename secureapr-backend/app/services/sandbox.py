import subprocess
import threading
import time
import uuid
from pathlib import Path
from ..config import settings


class SandboxError(Exception):
    pass


def storage_root() -> Path:
    return Path(settings.UPLOAD_DIR).resolve()


def check_mount_path(path) -> Path:
    """Only folders inside our storage directory may be mounted into a container."""
    p = Path(path).resolve()
    if storage_root() not in p.parents or not p.is_dir() or "," in str(p):
        raise SandboxError("Invalid sandbox path")
    return p


def docker_status() -> dict:
    try:
        v = subprocess.run(["docker", "version", "--format", "{{.Server.Version}}"],
                           capture_output=True, text=True, timeout=15)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return {"docker_available": False, "image_ready": False, "detail": "Docker not found or not responding"}
    if v.returncode != 0:
        return {"docker_available": False, "image_ready": False, "detail": "Docker is installed but not running"}
    img = subprocess.run(["docker", "image", "inspect", settings.SANDBOX_IMAGE],
                         capture_output=True, text=True, timeout=15)
    ready = img.returncode == 0
    detail = f"Docker {v.stdout.strip()}" + ("" if ready else f"; image '{settings.SANDBOX_IMAGE}' is not built")
    return {"docker_available": True, "image_ready": ready, "detail": detail}


def run_in_sandbox(work_dir, command: list[str], timeout: int | None = None) -> dict:
    """Run a command inside a disposable, locked-down container. The code is mounted read-only."""
    path = check_mount_path(work_dir)
    timeout = timeout or settings.SANDBOX_TIMEOUT
    name = f"secureapr-{uuid.uuid4().hex[:12]}"

    cmd = [
        "docker", "run", "--rm", "--name", name,
        "--network", "none",                              # no network
        "--read-only",                                    # read-only root filesystem
        "--cap-drop", "ALL",                              # no Linux capabilities
        "--security-opt", "no-new-privileges",
        "--pids-limit", "64",                             # stops fork bombs
        "--memory", settings.SANDBOX_MEMORY,
        "--memory-swap", settings.SANDBOX_MEMORY,         # no swap
        "--cpus", settings.SANDBOX_CPUS,
        "--user", "10001:10001",                          # non-root
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",      # only /tmp is writable
        "--mount", f"type=bind,source={path},target=/workspace,readonly",
        "--workdir", "/workspace",
        settings.SANDBOX_IMAGE, *command,
    ]
    # No "-e" flags: the container never sees our DB URL, API key or secret key.

    start = time.monotonic()
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except FileNotFoundError:
        raise SandboxError("Docker not found")

    timed_out = threading.Event()

    def kill():
        timed_out.set()
        subprocess.run(["docker", "kill", name], capture_output=True)

    timer = threading.Timer(timeout, kill)
    timer.start()
    out, truncated = bytearray(), False
    try:
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                break
            room = settings.SANDBOX_MAX_OUTPUT - len(out)
            if room > 0:
                out += chunk[:room]
            if len(chunk) > room:
                truncated = True          # keep draining so the container can't block
        proc.wait()
    finally:
        timer.cancel()

    return {
        "exit_code": proc.returncode,
        "output": out.decode("utf-8", errors="replace"),
        "timed_out": timed_out.is_set(),
        "truncated": truncated,
        "duration_s": round(time.monotonic() - start, 2),
    }


# ---------- self-test: proves the isolation actually works ----------
PROBES = {
    "whoami.py": "import os\nprint(os.getuid())\n",
    "net.py": (
        "import socket\n"
        "try:\n    socket.create_connection(('1.1.1.1', 53), timeout=3)\n    print('OPEN')\n"
        "except OSError:\n    print('BLOCKED')\n"
    ),
    "rofs.py": (
        "ok = []\n"
        "for p in ('/workspace/x.txt', '/etc/x.txt'):\n"
        "    try:\n        open(p, 'w').write('x')\n        ok.append(p)\n    except OSError:\n        pass\n"
        "print('WRITABLE ' + ','.join(ok) if ok else 'READONLY')\n"
    ),
    "env.py": (
        "import os\n"
        "print(sorted(k for k in os.environ if k in ('SECRET_KEY', 'DATABASE_URL', 'ANTHROPIC_API_KEY')))\n"
    ),
    "loop.py": "while True:\n    pass\n",
    "mem.py": "x = b'x' * (600 * 1024 * 1024)\nprint('ALLOCATED')\n",
}


def selftest() -> list[dict]:
    d = storage_root() / "_selftest"
    d.mkdir(parents=True, exist_ok=True)
    for name, code in PROBES.items():
        (d / name).write_text(code)

    checks = [
        ("Runs as non-root user", "whoami.py", 30, lambda r: r["output"].strip() == "10001"),
        ("Network is disabled", "net.py", 30, lambda r: "BLOCKED" in r["output"]),
        ("Filesystem is read-only", "rofs.py", 30, lambda r: "READONLY" in r["output"]),
        ("Host secrets are not visible", "env.py", 30, lambda r: r["output"].strip() == "[]"),
        ("Infinite loop is killed by timeout", "loop.py", 8, lambda r: r["timed_out"]),
        ("Memory limit is enforced", "mem.py", 30,
         lambda r: "ALLOCATED" not in r["output"] and r["exit_code"] != 0),
    ]
    results = []
    for title, script, timeout, ok in checks:
        try:
            r = run_in_sandbox(d, ["python", f"/workspace/{script}"], timeout=timeout)
            results.append({"name": title, "passed": bool(ok(r)), "detail": r["output"].strip()[:200],
                            "duration_s": r["duration_s"]})
        except Exception as e:
            results.append({"name": title, "passed": False, "detail": str(e), "duration_s": 0})
    return results