import hashlib
import json
import plistlib
import sqlite3

import pytest

from dgkn_code import intent, ios_inventory, terminal


def fixture(folder, ids, encrypted=False):
    folder.mkdir()
    (folder / "Info.plist").write_bytes(plistlib.dumps({"Product Type": "iPhone15,2", "Serial Number": "PRIVATE"}))
    (folder / "Manifest.plist").write_bytes(plistlib.dumps({"IsEncrypted": encrypted}))
    db = sqlite3.connect(folder / "Manifest.db")
    with db:
        db.execute("CREATE TABLE Files(fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER)")
        db.executemany("INSERT INTO Files VALUES(?,?,?,1)", [
            (f"{n:040x}", "AppDomain-PRIVATE" if n % 2 else "CameraRollDomain", "PRIVATE") for n in ids])
        db.execute("INSERT INTO Files VALUES('folder','HomeDomain','PRIVATE',2)")
    db.close()
    return folder


def test_local_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(terminal.config, "load", lambda: pytest.fail("No config or model required"))
    a = fixture(tmp_path / "Fall A", [1, 2, 3])
    b = fixture(tmp_path / "Fall B", [2, 4])
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    terminal.main(["--ios-compare", str(a), str(b), "--json"])
    raw = capsys.readouterr().out
    assert "PRIVATE" not in raw and str(a) not in raw and f"{1:040x}" not in raw
    report = json.loads(raw)
    assert report["ok"] and report["comparison"] == {"only_a": 2, "only_b": 1, "common": 1}
    assert report["A"]["inventory"] == dict(files=3, domains=2, app_domains=1, media_entries=1)
    assert report["B"]["sha256"]["Manifest.db"] == hashlib.sha256(before[b/"Manifest.db"]).hexdigest()
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    terminal.main(["--ios-backup", str(a)])
    assert "3 Dateieinträge" in capsys.readouterr().out


@pytest.mark.parametrize("reason", ["encrypted", "missing", "journal", "invalid"])
def test_partial_is_not_empty(tmp_path, reason, capsys):
    a = fixture(tmp_path / "case", [1], encrypted=reason == "encrypted")
    if reason == "missing":
        (a/"Manifest.db").unlink()
    if reason == "journal":
        (a/"Manifest.db-wal").touch()
    if reason == "invalid":
        (a/"Manifest.db").write_bytes(b"invalid")
    item = ios_inventory.inspect(a)["A"]
    assert item["warning"] and item["inventory"] is None
    with pytest.raises(SystemExit) as exc:
        terminal.main(["--ios-compare", str(a), str(a), "--json"])
    assert exc.value.code == 1 and not json.loads(capsys.readouterr().out)["ok"]


def test_changed_during_scan(tmp_path, monkeypatch):
    folder = fixture(tmp_path/"case", [])
    original = ios_inventory.index

    def change(path):
        result = original(path)
        (folder/"Status.plist").touch()
        return result

    monkeypatch.setattr(ios_inventory, "index", change)
    with pytest.raises(ValueError, match="geändert"):
        ios_inventory.inspect(folder)


def test_ios_commands():
    assert intent.match("Zwei iPhone-Backups vergleichen").command == "/ios compare"
    assert intent.match("Apple-Backup prüfen").command == "/ios backup"
    assert not intent.match("Wie kann ich Apple-Backups vergleichen?")
