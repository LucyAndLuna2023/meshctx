"""Real browser, real ASGI server, ephemeral local state and no user profile."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler

import pytest


@pytest.fixture(scope="session")
def server_url(tmp_path_factory):
    root = tmp_path_factory.mktemp("ui-home")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = dict(os.environ, HOME=str(root), USERPROFILE=str(root),
               APPDATA=str(root), MESHCTX_HOME=str(root / ".meshctx"),
               MESHCTX_AUTH_DISABLED="1", MESHCTX_LANG="zh", MESHCTX_PORT=str(port))
    for key in ("MESHCTX_CONFIG", "MESHCTX_DATA_DIR", "MESHCTX_PROFILE", "MESHCTX_PASSWORD"):
        env.pop(key, None)
    client = build_opener(ProxyHandler({}))
    with (root / "uvicorn.log").open("wb") as log:
        # A complete locale sweep makes thousands of calls from one IP.
        # Override only this isolated test process, never production limits.
        launch = ("import uvicorn,src.main as m; m.RATE_MAX=50000; "
                  "uvicorn.run(m.app,host='127.0.0.1',port=%d,lifespan='off')" % port)
        proc = subprocess.Popen([sys.executable, "-c", launch],
                                 env=env, stdout=log, stderr=log)
        try:
            for _ in range(300):
                if proc.poll() is not None:
                    pytest.fail((root / "uvicorn.log").read_text(errors="replace")[-1400:])
                try:
                    with client.open(url + "/health", timeout=3) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.2)
            else:
                pytest.fail("Local UI server startup timed out")
            yield url
        finally:
            proc.terminate()
            try:
                proc.wait(8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


# Release the sync Playwright event loop before non-UI tests call asyncio.run.
@pytest.fixture(scope="package")
def ui_browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page(ui_browser, server_url):
    ctx = ui_browser.new_context(locale="zh-CN", service_workers="block")
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(server_url + "/") else r.abort())
    page = ctx.new_page()
    page.set_default_timeout(7500)
    try:
        yield page
    finally:
        ctx.close()
