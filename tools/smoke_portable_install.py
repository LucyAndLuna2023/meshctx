"""Install the packaged CLI in a temporary home and run the installed service."""
import json
from pathlib import Path
import platform
import plistlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from smoke_phone_release import smoke_phone
from macos_release import ROOT, VERSION, check, digest, packages


def smoke(home):
    mac = sys.platform == "darwin"
    archive = ROOT / (packages(platform.machine())[1] if mac else "meshctx-linux.tar.gz")
    installer = ROOT / ("install-mac.sh" if mac else "install.sh")
    data = home / ".meshctx"
    (data / "memories").mkdir(parents=True)
    (home / ".local/bin").mkdir(parents=True)
    # Recreate a partial source installation on a non-default port.
    (data / "src/core").mkdir(parents=True)
    (data / "src/core/crypto.py").write_text("raise RuntimeError('old stub')\n")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    keep = {data / ".env": f"MESHCTX_PORT={port}\n", data / "memories/sample": "preserve"}
    for path, value in keep.items():
        path.write_text(value)

    # No system service registration, process lookup, or fallback daemon on the runner.
    # We execute the generated plist explicitly and own the process lifetime below.
    tools = home / "tools"
    tools.mkdir()
    for cmd in ("launchctl", "pgrep", "lsof", "nohup", "curl", "ss"):
        (tools / cmd).symlink_to("/usr/bin/false")
    (tools / "sleep").symlink_to("/usr/bin/true")
    system = "/usr/bin:/bin:/usr/sbin:/sbin"
    env = dict(HOME=str(home), PATH=system, LANG="en_US.UTF-8")
    install_env = dict(env, PATH=f"{tools}:{system}", MESHCTX_PORTABLE_FILE=str(archive),
                       MESHCTX_PORTABLE_SHA256=digest(archive))
    subprocess.run(["/bin/bash", "-s", "--", "--exact"], cwd=home, env=install_env,
                   input=installer.read_bytes(), timeout=180, check=True)
    for path, value in keep.items():
        check(path.read_text() == value, f"Changed user data: {path.name}")
    check(not (data / "config.yaml").exists(), "Probe used the real profile")
    if mac:
        agent = home / "Library/LaunchAgents/com.meshctx.server.plist"
        launch = plistlib.loads(agent.read_bytes())
        args = launch["ProgramArguments"]
        check(args == [str(data / "meshctx/meshctx"), "start", "--port", str(port)],
              "Wrong program or port")
        check(launch["WorkingDirectory"] == str(data), "Wrong working directory")
        env.update(launch["EnvironmentVariables"])
    else:
        args = [str(home / "bin/meshctx"), "start"]
        check((home / ".local/bin/meshctx").resolve() == home / "bin/meshctx", "Bad CLI link")
    with subprocess.Popen(args, cwd=data, env=env) as server:
        try:
            url = f"http://127.0.0.1:{port}/health"
            stop = time.monotonic() + 90
            client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            while time.monotonic() < stop:
                check(server.poll() is None, "Installed service exited during startup")
                try:
                    with client.open(url, timeout=5) as response:
                        result = json.load(response)
                except OSError:
                    time.sleep(1)
                    continue
                check(result.get("service") == "meshctx" and result.get("version") == VERSION,
                      "Wrong service or version")
                docs = ("auth.js", "auth.css", "legal-i18n.js", "profile.html", "getting-started.html")
                for name in docs:
                    route = "getting-started" if name == "getting-started.html" else name
                    with client.open(f"http://127.0.0.1:{port}/{route}", timeout=8) as page:
                        check(page.status == 200 and page.read() == (ROOT / "docs" / name).read_bytes(),
                              "Unexpected web resource: " + route)
                smoke_phone(port)
                print("PASS: 5 installed web resources matched the release")
                print(f"PASS: native installer and /health v{VERSION} on {platform.machine()}")
                return
            raise TimeoutError("Installed service failed to start")
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()


if __name__ == "__main__":
    check(sys.platform in ("darwin", "linux"), "Run on a native Mac or Linux runner")
    with tempfile.TemporaryDirectory(prefix="meshctx install ") as tmp:
        smoke(Path(tmp).resolve())
