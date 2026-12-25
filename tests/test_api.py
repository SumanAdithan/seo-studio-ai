import threading
import time

import requests

from seo_studio import api, db


def _start():
    """Start the API in a thread; fail with the real reason if it can't start (slow CI machines get 30 s)."""
    box, errors = {}, []
    ready = threading.Event()

    def on_ready(httpd, info):
        box.update(info, httpd=httpd)
        ready.set()

    def run():
        try:
            api.serve(ready=on_ready)
        except Exception as err:  # noqa: BLE001 - shown in the assertion below
            errors.append(repr(err))
            ready.set()

    threading.Thread(target=run, daemon=True).start()
    assert ready.wait(30), "API did not start within 30 s"
    assert not errors, f"API failed to start: {errors}"
    return box


def test_token_is_required_and_data_is_served(site_dir, tmp_path):
    box = _start()
    base, h = f"http://127.0.0.1:{box['port']}/api", {"X-SEO-Studio-Token": box["token"]}
    try:
        assert requests.get(base + "/health", timeout=5).status_code == 401
        assert requests.get(base + "/health", headers={"X-SEO-Studio-Token": "wrong"}, timeout=5).status_code == 401
        assert requests.get(base + "/health", headers=h, timeout=5).json()["ok"] is True
        assert requests.get(base + "/sites", headers=h, timeout=5).json()[0]["id"] == "demo"
        db.save_daily("demo", [{"date": "2026-12-01", "clicks": 3, "impressions": 40, "ctr": 0.075, "position": 8.1}])
        assert requests.get(base + "/sites/demo/daily", headers=h, timeout=5).json()[0]["clicks"] == 3

        page = tmp_path / "p.html"
        page.write_text("<html><head><title>Crop Image Online</title></head><body><main><h1>Crop image</h1></main></body></html>", encoding="utf-8")
        job = requests.post(base + "/sites/-/run/audit_page", json={"source": str(page), "keyword": "crop image"},
                            headers=h, timeout=5).json()["job"]
        for _ in range(50):
            state = requests.get(f"{base}/jobs/{job}", headers=h, timeout=5).json()
            if state["status"] != "running":
                break
            time.sleep(0.1)
        assert state["status"] == "done" and state["result"]["h1"] == ["Crop image"]
        latest = requests.get(base + "/sites/demo/runs?kind=audit", headers=h, timeout=5).json()
        assert latest == [] or latest[0]["kind"] == "audit"
    finally:
        box["httpd"].shutdown()


def test_sites_can_be_created_and_edited_and_report_files_are_served(site_dir, tmp_path):
    box = _start()
    base, h = f"http://127.0.0.1:{box['port']}/api", {"X-SEO-Studio-Token": box["token"]}
    try:
        assert requests.get(base + "/health", headers=h, timeout=5).json()["home"]
        new = {"id": "second", "name": "Second", "domain": "https://second.test", "search_console_property": "sc-domain:second.test"}
        assert requests.post(base + "/sites", json=new, headers=h, timeout=5).status_code == 201
        assert requests.post(base + "/sites", json=new, headers=h, timeout=5).status_code == 409
        assert requests.post(base + "/sites", json={"id": "x"}, headers=h, timeout=5).status_code == 400
        saved = requests.post(base + "/sites/second/profile", json={"country": "IN", "id": "renamed"}, headers=h, timeout=5).json()
        assert saved["country"] == "IN" and saved["id"] == "second"

        from seo_studio import paths
        inside = paths.HOME / "r.md"
        inside.write_text("# Report", encoding="utf-8")
        run_id = db.save_run("second", "monthly", {}, {}, str(inside))
        assert requests.get(f"{base}/runs/{run_id}/file", headers=h, timeout=5).json()["text"] == "# Report"
        outside = db.save_run("second", "monthly", {}, {}, __file__)
        assert requests.get(f"{base}/runs/{outside}/file", headers=h, timeout=5).status_code == 404
    finally:
        box["httpd"].shutdown()


def test_engine_stops_when_the_app_closes_its_stdin():
    import subprocess
    import sys
    proc = subprocess.Popen([sys.executable, "-c", "import sys; from seo_studio.api import main; main(sys.argv[1:])", "--exit-with-stdin"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert '"port"' in proc.stdout.readline()
        proc.stdin.close()
        assert proc.wait(timeout=20) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
