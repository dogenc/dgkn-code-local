import asyncio
import json
from pathlib import Path
import subprocess
import sys
import time

import pytest

from dgkn_code import config, connectors, jobs, skills, terminal
from dgkn_code.app import DGKNApp
from dgkn_code.connectors import GITHUB, GITLAB


@pytest.mark.parametrize("url, provider, repo", [
    ("https://github.com/dogenc/dgkn-code-local.git", GITHUB, "dogenc/dgkn-code-local"),
    ("git@github.com:org/demo.git", GITHUB, "org/demo"),
    ("ssh://git@gitlab.com/group/sub/demo.git", GITLAB, "group/sub/demo"),
    ("https://gitlab.com/group/project/", GITLAB, "group/project"),
])
def test_origins(url, provider, repo):
    assert connectors.parse_origin(url) == (provider, repo)


@pytest.mark.parametrize("url", [
    "https://github.com.bad/owner/repo", "https://token@github.com/me/project",
    "https://github.com/a/../b", "git@github.com:org/repo?password=token",
    "https://gitlab.com/../repo", "file:///tmp/demo", "https://github.com/a/repo/issues",
    "https://github.com/org/repo\n", "https://gitlab.com/a//repo",
])
def test_untrusted_origin(url):
    with pytest.raises(ValueError) as error:
        connectors.parse_origin(url)
    assert "token" not in str(error.value)


@pytest.mark.parametrize("argument", ["issue -1", "issue 1 --method POST", "pr 1;ls", "api", "runs 7", "mr 4"])
def test_fixed_actions(argument):
    with pytest.raises(ValueError):
        connectors.parse_action(GITHUB, argument)


def test_gitlab_routes_and_github_filter():
    assert connectors.endpoint(GITLAB, "a/b/c", "mr", "42") == "projects/a%2Fb%2Fc/merge_requests/42"
    assert connectors.endpoint(GITHUB, "a/b", "files", "1") == "repos/a/b/pulls/1/files?per_page=30"
    assert connectors.render(GITHUB, "me", {"login": "dev", "email": "secret"}) == "GitHub · angemeldet als @dev"
    rows = [{"number": 2, "title": "pr", "pull_request": {}}, {"number": 4, "title": "issue"}]
    result = connectors.render(GITHUB, "issues", rows)
    assert "#4" in result and "#2" not in result
    assert "failed" in connectors.render(GITLAB, "pipelines", [{"id": 4, "status": "failed"}])
    assert "success" in connectors.render(GITHUB, "runs", {"workflow_runs": [{"id": 3, "conclusion": "success"}]})
    assert "branch → main" in connectors.render(GITLAB, "mr", {
        "iid": 4, "title": "Patch", "target_branch": "main", "source_branch": "branch"})


def test_real_local_git_and_mock_cli(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "remote", "add", "origin", "git@github.com:org/project.git"], cwd=tmp_path, check=True)
    capture = connectors.capture
    executable = connectors.executable
    requests = []

    async def simulate(argv, cwd, error, *args):
        if argv[0] == "fake":
            requests.append(argv)
            assert Path(cwd) != tmp_path
            return json.dumps({"number": 5, "title": "Help", "body": "Text\n\x1b[31mred\u202e", "token": "PRIVATE"})
        return await capture(argv, cwd, error, *args)

    monkeypatch.setattr(connectors, "capture", simulate)
    monkeypatch.setattr(connectors, "executable", lambda n, root: executable(n, root) if n == "git" else "fake")
    job = jobs.Job(1, "test", time.monotonic())

    async def run():
        assert "github.com/org/project" in await connectors.status(tmp_path)
        with pytest.raises(ValueError):
            await connectors.fetch(job, tmp_path, GITLAB, "issue", "5")
        assert not requests
        await connectors.fetch(job, tmp_path, GITHUB, "issue", "5")
        assert requests == [["fake", "api", "--hostname", "github.com", "--method", "GET",
                             "repos/org/project/issues/5"]]
        assert "Help" in job.output and "Text" in job.output
        assert all(s not in job.output for s in ("PRIVATE", "\x1b", "\u202e"))

    asyncio.run(run())


def test_capture_limits_and_redacts_errors(tmp_path):
    async def run():
        with pytest.raises(ValueError, match="zu groß"):
            await connectors.capture([sys.executable, "-c", "print('x'*200000)"], tmp_path, "error", 20)
        with pytest.raises(ValueError, match="^error$"):
            await connectors.capture([sys.executable, "-c", "raise SystemExit('secret')"], tmp_path, "error")
    asyncio.run(run())


def test_connector_and_local_brief(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "load", lambda: dict(config.DEFAULTS, auto_approve=True))
    monkeypatch.setattr(skills, "begin_session", lambda **kw: None)
    app = DGKNApp(tmp_path, no_intro=True)
    monkeypatch.setattr(app, "_after_intro", lambda _: None)
    monkeypatch.setattr(app, "detect_hardware", lambda: None)
    monkeypatch.setattr(app, "_poll_tick", lambda: None)
    calls = []

    async def fake_fetch(job, root, provider, action, number):
        assert provider == GITHUB and action == "issue" and number == "9"
        job.append("untrusted issue body")
        return "abgerufen"

    async def fake_model(root, cfg, mode, goal, stdin, **kwargs):
        calls.append((mode, goal, stdin))
        return {"answer": "summary"}

    monkeypatch.setattr(connectors, "fetch", fake_fetch)
    monkeypatch.setattr(terminal, "run", fake_model)

    async def run():
        async with app.run_test(size=(110, 36)) as pilot:
            await app.handle_command("/github issue 9")
            assert not app.job_pool.items
            app.ws.trusted = True
            await app.handle_command("/github issue 9")
            await app.job_pool.get(1).task
            assert not calls
            for key, count in (("enter", 1), ("j", 2)):
                await app.handle_command("/brief 1 Risiken prüfen")
                await pilot.pause(.3)
                await pilot.press(key)
                await app.agent_worker.wait()
                assert len(app.job_pool.items) == count
            await app.job_pool.get(2).task
            assert calls == [("team", "Risiken prüfen", "untrusted issue body")]
            assert "summary" in app.job_pool.get(2).output

    asyncio.run(run())
