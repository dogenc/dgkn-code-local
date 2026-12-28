"""Standalone, read-only MCP server for one explicitly selected SQLite database."""
import json
from pathlib import Path
import sqlite3
import sys
import time

from mcp.server.fastmcp import FastMCP

server = FastMCP("DGKN SQLite")


def query(table=None, limit=0):
    path = Path(sys.argv[1])
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        deadline = time.monotonic() + 4
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 10000)
        if hasattr(db, "setlimit"):
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2_000_000)
        tables = [name for name, in db.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "AND sql LIKE 'CREATE TABLE %' ORDER BY name LIMIT 101")]
        if table is None:
            return {"tables": tables[:100], "more": len(tables) > 100}
        if table not in tables[:100]:
            raise ValueError("Tabelle fehlt oder ist nicht freigegeben.")
        quoted = '"' + table.replace('"', '""') + '"'
        if not limit:
            return [{"name": r[1], "type": r[2], "primary_key": bool(r[5])}
                    for r in db.execute(f"PRAGMA table_info({quoted})")]
        cursor = db.execute(f"SELECT * FROM {quoted} LIMIT ?", (limit,))
        rows = []
        for row in cursor:
            rows.append([f"<{len(v)} Bytes>" if isinstance(v, bytes) else
                         v[:500] if isinstance(v, str) else v for v in row])
        return {"columns": [c[0] for c in cursor.description], "rows": rows}
    finally:
        db.close()


@server.tool()
def tables() -> str:
    """List up to 100 ordinary tables."""
    return json.dumps(query(), ensure_ascii=False)


@server.tool()
def columns(table: str) -> str:
    """Show column names, data types and primary keys."""
    return json.dumps(query(table), ensure_ascii=False)


@server.tool()
def sample(table: str, limit: int = 5) -> str:
    """Read the first 1 to 20 rows. May expose private data."""
    if not 1 <= limit <= 20:
        raise ValueError("Limit muss zwischen 1 und 20 liegen.")
    return json.dumps(query(table, limit), ensure_ascii=False)


if __name__ == "__main__":
    server.run(transport="stdio")
