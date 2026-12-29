"""Run generated Python in a disposable offline WebAssembly guest. Never import it here."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from .common import Stop, check, digest, read
from .numerics import _unique

HOME = Path(sys.prefix) / "pwo-python"
WORKER = Path(__file__).with_name("_python_worker.mjs")
LOCK = Path(__file__).with_name("pyodide.json")
BINARY = "deno.exe" if os.name == "nt" else "deno"
LIMIT = 4_000_000


def engine():
    lib = HOME / "lib"
    exe = HOME / BINARY
    files = read(LOCK)
    check(exe.is_file() and lib.is_dir(), "Install the Python guest with python -m pwo.python_guest")
    check(set(p.name for p in lib.iterdir()) == files.keys()
          and all((lib / name).resolve() == lib / name and digest(lib / name) == expected
                  for name, expected in files.items()), "Changed guest runtime")
    return dict(worker=digest(WORKER), libraries=digest(LOCK), deno=digest(exe), host=digest(Path(__file__)))


def execute(source, phase, data, *, seed=None, state=None, seconds=180):
    import psutil
    check(phase in ("fit", "score"), "Unknown guest phase")
    engine()
    lib = str(HOME / "lib")
    check("," not in lib, "Guest runtime path cannot contain commas")
    job = json.dumps(dict(source=source, phase=phase, data=data, seed=seed, state=state),
                     separators=(",", ":"), allow_nan=False).encode()
    cmd = [str(HOME / BINARY), "run", "--quiet", "--no-config", "--no-prompt", "--cached-only",
           "--no-remote", "--no-npm", "--no-lock", "--deny-net", "--deny-env", "--deny-run",
           "--deny-sys", "--deny-ffi", "--deny-write", "--allow-read="+lib, str(WORKER.resolve()), lib]
    with tempfile.TemporaryDirectory(prefix="pwo-py-") as tmp:
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        env.update(TMP=tmp, TEMP=tmp, TMPDIR=tmp, DENO_DIR=tmp, DENO_NO_UPDATE_CHECK="1")
        with subprocess.Popen(cmd, cwd=tmp, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc, ThreadPoolExecutor(2) as pool:
            def send():
                with proc.stdin:
                    proc.stdin.write(job)

            deadline = time.monotonic() + seconds
            try:
                pool.submit(send)
                reader = pool.submit(proc.stdout.read, LIMIT+1)
                process = psutil.Process(proc.pid)
                while proc.poll() is None:
                    check(time.monotonic() < deadline, "Python guest time limit")
                    check(not reader.done() or len(reader.result()) <= LIMIT, "Python guest output limit")
                    try:
                        check(process.memory_info().rss < 1_500_000_000, "Python guest memory limit")
                    except psutil.NoSuchProcess:
                        break
                    time.sleep(.05)
                output = reader.result(timeout=3)
                check(proc.wait() == 0 and len(output) <= LIMIT, "Python guest failed or exceeded output limit")
            finally:
                if proc.poll() is None:
                    proc.kill()
    try:
        result = json.loads(output, object_pairs_hook=_unique)
        check(isinstance(result, dict), "Invalid guest response")
        if "error" in result:
            raise Stop("Experiment error: " + str(result["error"])[:1400])
        check(set(result) == {"output"}, "Invalid guest envelope")
        json.dumps(result, allow_nan=False)
        return result["output"]
    except (ValueError, RecursionError) as exc:
        raise Stop("Invalid guest JSON") from exc


def install():
    """Explicit networked setup in the active environment. Study processes never install packages."""
    import platform
    import urllib.request
    system = {"win32": "win32", "linux": "linux", "darwin": "darwin"}[sys.platform]
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}[
        platform.machine().lower()]
    package = f"@deno/{system}-{arch}" + ("-gnu" if system == "linux" else "")
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    check(npm, "Install npm before setting up the Python guest")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([npm, "install", "--ignore-scripts", "--no-audit", "--no-fund", "--prefix", tmp,
                        package+"@2.9.10", "pyodide@0.29.3"], cwd=tmp, check=True, timeout=300)
        modules = Path(tmp) / "node_modules"
        lib = modules / "pyodide"
        for name, expected in read(LOCK).items():
            file = lib / name
            if not file.exists():
                url = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/" + name
                with urllib.request.urlopen(url, timeout=120) as response:
                    file.write_bytes(response.read())
            check(digest(file) == expected, "Guest package checksum mismatch")
        (HOME / "lib").mkdir(parents=True, exist_ok=True)
        for name in read(LOCK):
            shutil.copyfile(lib / name, HOME / "lib" / name)
        shutil.copy2(modules / package / BINARY, HOME / BINARY)
    print(engine())


if __name__ == "__main__":
    install()
