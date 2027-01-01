import asyncio
from types import SimpleNamespace
import pytest
from dgkn_code import config, storage, history


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "private")
    h = history.History()
    h.storage_root = root
    return root, h


def test_only_created_files_and_later_edits(project):
    root, h = project
    old = root / "old"
    old.write_bytes(b"old")
    h.write(root, old, b"existing")
    path = root / "new"
    h.write(root, path, b"new")
    h.write(root, path, b"edit")
    rows = storage.inventory(root)
    assert len(rows) == 1 and rows[0].path == path and not rows[0].protected
    path.write_bytes(b"mine")
    storage.remove(root, rows)
    assert storage.inventory(root)[0].protected and path.read_bytes() == b"mine"
    storage.remove(root, storage.inventory(root))
    assert path.exists() and old.exists()


def test_storage_confirm_and_isolate(project):
    root, h = project
    path = root / "new"
    h.write(root, path, b"abc")
    folder = storage.folder(root)
    cache = folder / ("preview-" + "a" * 20 + "-1.png")
    cache.write_bytes(b"x")
    other = folder / "other.png"
    other.write_bytes(b"x")

    async def confirm(*args):
        assert args[-1].danger and not args[-1].allowed
        return reply

    async def info(text):
        output.append(text)

    output = []
    app = SimpleNamespace(
        ws=SimpleNamespace(cwd=root), ask_permission=confirm, info=info
    )
    reply = "no"
    asyncio.run(storage.command(app, ["clean"]))
    assert cache.exists()
    reply = "yes"
    asyncio.run(storage.command(app, ["clean"]))
    assert not cache.exists() and path.exists() and other.exists()
    key = storage.inventory(root)[0].key
    asyncio.run(storage.command(app, ["show", key]))
    assert "abc" in output[-1]
    asyncio.run(storage.command(app, ["delete", key]))
    assert not path.exists() and storage.inventory(root) == []


def test_storage_rejects_replaced_links_and_cross_project_paths(project):
    root, h = project
    path = root / "new"
    h.write(root, path, b"abc")
    outside = root.parent / "private.txt"
    outside.write_bytes(b"abc")
    rows = storage.inventory(root)
    path.unlink()
    path.symlink_to(outside)
    storage.save(
        root, {"../private.txt": storage.digest(b"abc"), "new": storage.digest(b"abc")}
    )
    storage.remove(root, rows)
    assert storage.inventory(root) == [] and path.is_symlink() and outside.exists()


def test_index_compaction_keeps_solutions(project):
    from dgkn_code import knowledge

    root, _ = project
    with knowledge.database(root) as db:
        db.execute("INSERT INTO notes(error,solution) VALUES('error','fix')")
        db.execute("INSERT INTO files VALUES('path','digest')")
        db.execute("INSERT INTO chunks VALUES('path',1,'body')")
    storage.clear_index(root)
    with knowledge.database(root) as db:
        assert db.execute("SELECT solution FROM notes").fetchall() == [("fix",)]
        assert not db.execute("SELECT * FROM files").fetchall()
        assert not db.execute("SELECT * FROM chunks").fetchall()
