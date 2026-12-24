import json

from seo_studio import paths, providers, serp


def test_plugin_is_loaded_from_config_and_used_for_search(site_dir, tmp_path, monkeypatch):
    plugin = tmp_path / "fake_plugin.py"
    plugin.write_text(
        "class S:\n"
        "    name = 'fake'\n"
        "    def search(self, keywords, country, language):\n"
        "        return {k: {'results': [{'title': 'Tool ' + country, 'url': 'https://www.tool.example/x'}],\n"
        "                    'people_also_ask': ['Is it free?'], 'related_searches': ['tool online']} for k in keywords}\n"
        "def register(api):\n"
        "    api.add_search(S())\n", encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"plugins": [str(plugin)]}), encoding="utf-8")
    monkeypatch.setattr(providers, "CONFIG", config)
    providers.reset()
    assert [p.name for p in providers.registry().search] == ["fake"]
    got = serp.lookup("demo", ["image compressor"])["image compressor"]
    assert got["source"] == "fake" and got["results"][0]["domain"] == "tool.example"
    assert got["results"][0]["title"] == "Tool US" and got["people_also_ask"] == ["Is it free?"]


def test_broken_plugin_is_reported_not_fatal(tmp_path, monkeypatch):
    bad = tmp_path / "bad.py"
    bad.write_text("raise ValueError('boom')", encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"plugins": [str(bad)]}), encoding="utf-8")
    monkeypatch.setattr(providers, "CONFIG", config)
    providers.reset()
    reg = providers.registry()
    assert reg.search == [] and "boom" in reg.errors[0]


def test_no_provider_explains_the_saved_page_fallback(site_dir):
    got = serp.lookup("demo", ["crop image"])["crop image"]
    assert "save the results page with Ctrl+S" in got["error"] and "crop-image.html" in got["error"]


def test_data_folder_is_outside_the_code():
    assert "src" not in paths.HOME.parts


def test_check_setup_works_before_google_is_connected():
    from seo_studio import server
    r = server.check_setup()
    assert r["google"]["connected"] is False and "seo-studio login" in r["google"]["next_step"]
    assert r["bing"]["key"] is False and "search" in r["providers"]


def test_plugin_path_can_be_relative_to_the_data_folder(tmp_path, monkeypatch):
    (tmp_path / "plugins").mkdir()
    (tmp_path / "plugins" / "p.py").write_text(
        "class T:\n    name = 'rel'\n    def interest(self, batches, country):\n        return []\n"
        "def register(api):\n    api.add_trends(T())\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    config = tmp_path / "data" / "config.json"
    config.write_text(json.dumps({"plugins": ["../plugins/p.py"]}), encoding="utf-8")
    monkeypatch.setattr(providers, "CONFIG", config)
    providers.reset()
    assert [p.name for p in providers.registry().trends] == ["rel"]


def test_tool_runs_are_recorded_in_the_database(tmp_path):
    from seo_studio import db, server
    page = tmp_path / "p.html"
    page.write_text("<html><head><title>Image Compressor Online</title></head><body><main><h1>Image compressor</h1>"
                    "<p>A free image compressor that makes files smaller on your device.</p></main></body></html>", encoding="utf-8")
    server.audit_page(str(page), "image compressor")
    runs = db.runs(kind="audit")
    assert len(runs) == 1 and runs[0]["params"]["keyword"] == "image compressor"
    assert db.run(runs[0]["id"])["result"]["h1"] == ["Image compressor"]


def test_memory_imports_old_json_once_then_uses_the_database(site_dir):
    from seo_studio import memory
    from seo_studio import site as s
    (s.folder("demo") / "memory.json").write_text(json.dumps({
        "changes": [{"id": 1, "date": "2026-11-18", "page": "/pan", "what": "new title", "keyword": "pan"}],
        "lessons": ["titles matter"]}), encoding="utf-8")
    assert memory.load("demo")["changes"][0]["what"] == "new title"
    memory.log_change("demo", "/pan", "more text", "pan", "2026-12-21")
    data = memory.load("demo")
    assert [c["what"] for c in data["changes"]] == ["new title", "more text"] and data["lessons"] == ["titles matter"]


def test_list_results_are_recorded_too(monkeypatch):
    from seo_studio import db, server, speed
    monkeypatch.setattr(speed, "check", lambda url, strategy="mobile": {"url": url, "performance_score": 97})
    server.page_speed(paths=["https://example.com/"])
    assert db.run(db.runs(kind="speed")[0]["id"])["result"]["items"][0]["performance_score"] == 97
