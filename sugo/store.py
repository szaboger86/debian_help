"""A súgó tartalmának tárolása egyetlen SQLite fájlban (GUI-független).

Tartalom: menüfa (mappák és oldalak), az oldalak Qt-s HTML szövege, oldalankénti
előzmények (utolsó MAX_SNAPSHOTS mentés), Kuka (visszaállítható törlés), képek
(blobként) és teljes szöveges keresés (FTS5, ékezetfüggetlen).

Egy fájl marad: journal_mode=DELETE, így nincs -wal/-shm kísérőfájl.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1
MAX_SNAPSHOTS = 10
ASSET_SCHEME = "sugo-asset:"      # NEM "sugo-asset://12": a Qt a "12" hostot IP-címnek venné (0.0.0.12)

_SCHEMA = """
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE nodes(
    id         INTEGER PRIMARY KEY,
    parent_id  INTEGER REFERENCES nodes(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL CHECK(kind IN ('folder','page')),
    title      TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    html       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT
);
CREATE INDEX nodes_parent ON nodes(parent_id, sort_order);

CREATE TABLE snapshots(
    id       INTEGER PRIMARY KEY,
    node_id  INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    html     TEXT NOT NULL,
    saved_at TEXT NOT NULL
);
CREATE INDEX snapshots_node ON snapshots(node_id, id);

CREATE TABLE assets(
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    mime       TEXT NOT NULL,
    data       BLOB NOT NULL,
    sha256     TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE VIRTUAL TABLE nodes_fts USING fts5(
    title, text, tokenize='unicode61 remove_diacritics 2'
);
"""

# Séma-migrációk: {régi_verzió: [SQL utasítások]} - jelenleg nincs (a v1 az első).
_MIGRATIONS: dict[int, list[str]] = {}


class StoreError(Exception):
    """Az adatbázis nem nyitható meg / érvénytelen művelet."""


@dataclass(frozen=True)
class Node:
    id: int
    parent_id: int | None
    kind: str                # 'folder' | 'page'
    title: str
    sort_order: int
    created_at: str
    updated_at: str
    deleted_at: str | None

    @property
    def is_folder(self) -> bool:
        return self.kind == "folder"


@dataclass(frozen=True)
class Snapshot:
    id: int
    node_id: int
    saved_at: str


@dataclass(frozen=True)
class SearchHit:
    node_id: int
    title: str
    snippet: str


@dataclass(frozen=True)
class Asset:
    id: int
    name: str
    mime: str
    data: bytes


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class _TextExtractor(HTMLParser):
    """HTML -> kereshető sima szöveg (a <head>/<style>/<script> tartalma kimarad)."""

    _SKIP = {"head", "style", "script", "title"}
    _BREAK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "pre", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BREAK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self._BREAK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    """Az HTML látható szövege, egyszerű szóközökkel és sortörésekkel."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\r\f\v ]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{2,}", "\n", text).strip()


def asset_url(asset_id: int) -> str:
    return f"{ASSET_SCHEME}{asset_id}"


def parse_asset_url(url: str) -> int | None:
    """'sugo-asset:12' (vagy a régi 'sugo-asset://12') -> 12, más hivatkozásra None."""
    if url.startswith(ASSET_SCHEME):
        tail = url[len(ASSET_SCHEME):]
        if tail.startswith("//"):
            tail = tail[2:]
        if tail.isdigit():
            return int(tail)
    return None


_ASSET_REF = re.compile(re.escape(ASSET_SCHEME) + r"(?://)?(\d+)")


class Store:
    """Egy megnyitott súgó-adatbázis. Létrehozás: Store.create(), megnyitás: Store.open()."""

    def __init__(self, conn: sqlite3.Connection, path: Path):
        self._conn = conn
        self.path = path

    # ------------------------------------------------------------------
    # Létrehozás / megnyitás / lezárás
    # ------------------------------------------------------------------
    @classmethod
    def create(cls, path, name: str = "Debian Súgó") -> "Store":
        path = Path(path)
        if path.exists():
            raise StoreError(f"A fájl már létezik: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = cls._connect(path)
        try:
            conn.executescript(_SCHEMA)
            conn.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", [
                ("schema_version", str(SCHEMA_VERSION)),
                ("name", name),
                ("created_at", _now()),
            ])
            conn.commit()
        except Exception:
            conn.close()
            path.unlink(missing_ok=True)
            raise
        log.info("Új adatbázis létrehozva: %s", path)
        return cls(conn, path)

    @staticmethod
    def probe_version(path) -> int:
        """Egy fájl súgó-adatbázis-sémaverziója. Semmit nem módosít (csak olvasva, immutable
        módban nyitja). StoreError, ha nem súgó-adatbázis vagy újabb verziójú, mint a program."""
        path = Path(path)
        if not path.is_file():
            raise StoreError(f"Az adatbázis nem található: {path}")
        probe = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        try:
            row = probe.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        except sqlite3.DatabaseError as e:
            raise StoreError(f"Nem súgó-adatbázis: {path} ({e})") from e
        finally:
            probe.close()
        if row is None:
            raise StoreError(f"Nem súgó-adatbázis (nincs sémaverzió): {path}")
        version = int(row[0])
        if version > SCHEMA_VERSION:
            raise StoreError(
                f"Az adatbázis újabb verziójú (v{version}), mint a program (v{SCHEMA_VERSION}).")
        return version

    @classmethod
    def open(cls, path) -> "Store":
        """Megnyit egy meglévő súgó-adatbázist. Idegen fájlhoz NEM nyúl: előbb csak olvasva
        ellenőrzi a sémaverziót, és csak utána állítja be a kapcsolatot (journal_mode stb.)."""
        path = Path(path)
        version = cls.probe_version(path)
        try:
            conn = cls._connect(path)
        except sqlite3.DatabaseError as e:
            raise StoreError(f"Az adatbázis nem nyitható meg: {path} ({e})") from e
        store = cls(conn, path)
        store._migrate(version)
        log.info("Adatbázis megnyitva: %s (séma v%s)", path, version)
        return store

    @staticmethod
    def _connect(path: Path) -> sqlite3.Connection:
        conn = sqlite3.connect(str(path), isolation_level=None)   # a tranzakciókat mi kezeljük
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA journal_mode=DELETE")
            conn.execute("PRAGMA synchronous=FULL")
        except BaseException:
            conn.close()
            raise
        return conn

    def _migrate(self, version: int) -> None:
        while version < SCHEMA_VERSION:
            with self._tx():
                for sql in _MIGRATIONS[version]:
                    self._conn.execute(sql)
                version += 1
                self.set_meta("schema_version", str(version))
                log.info("Adatbázis-séma frissítve: v%s", version)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @contextmanager
    def _tx(self):
        """Egy tranzakció: siker esetén COMMIT, hiba esetén ROLLBACK. Egymásba ágyazható."""
        if self._conn.in_transaction:
            yield
            return
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self._conn.execute("ROLLBACK")
            raise
        else:
            self._conn.execute("COMMIT")

    def transaction(self):
        """Nyilvános tranzakció-környezet: több művelet egyben (hiba esetén mind visszagörbül)."""
        return self._tx()

    # ------------------------------------------------------------------
    # Meta
    # ------------------------------------------------------------------
    def get_meta(self, key: str, default: str | None = None) -> str | None:
        row = self._conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_meta(self, key: str, value: str) -> None:
        with self._tx():
            self._conn.execute(
                "INSERT INTO meta(key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    @property
    def name(self) -> str:
        return self.get_meta("name", "") or ""

    # ------------------------------------------------------------------
    # Csomópontok (mappák és oldalak)
    # ------------------------------------------------------------------
    _NODE_COLS = "id, parent_id, kind, title, sort_order, created_at, updated_at, deleted_at"

    @staticmethod
    def _node(row: sqlite3.Row) -> Node:
        return Node(row["id"], row["parent_id"], row["kind"], row["title"], row["sort_order"],
                    row["created_at"], row["updated_at"], row["deleted_at"])

    def get_node(self, node_id: int) -> Node:
        row = self._conn.execute(
            f"SELECT {self._NODE_COLS} FROM nodes WHERE id=?", (node_id,)).fetchone()
        if row is None:
            raise StoreError(f"Nincs ilyen elem: {node_id}")
        return self._node(row)

    def _require_folder_parent(self, parent_id: int | None) -> None:
        if parent_id is None:
            return
        parent = self.get_node(parent_id)
        if not parent.is_folder:
            raise StoreError("Oldal alá nem lehet elemet tenni, csak mappa alá.")
        if parent.deleted_at is not None:
            raise StoreError("Törölt mappa alá nem lehet elemet tenni.")

    def _next_order(self, parent_id: int | None) -> int:
        row = self._conn.execute(
            "SELECT COALESCE(MAX(sort_order) + 1, 0) AS n FROM nodes WHERE parent_id IS ?",
            (parent_id,)).fetchone()
        return row["n"]

    def _add(self, parent_id, kind, title, html) -> int:
        title = title.strip()
        if not title:
            raise StoreError("A cím nem lehet üres.")
        with self._tx():
            self._require_folder_parent(parent_id)
            now = _now()
            cur = self._conn.execute(
                "INSERT INTO nodes(parent_id, kind, title, sort_order, html, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (parent_id, kind, title, self._next_order(parent_id), html, now, now))
            node_id = cur.lastrowid
            self._fts_set(node_id, title, html_to_text(html))
            if kind == "page" and html:
                self._add_snapshot(node_id, html, now)
        return node_id

    def add_folder(self, parent_id: int | None, title: str) -> int:
        return self._add(parent_id, "folder", title, "")

    def add_page(self, parent_id: int | None, title: str, html: str = "") -> int:
        return self._add(parent_id, "page", title, html)

    def children(self, parent_id: int | None, include_deleted: bool = False) -> list[Node]:
        sql = f"SELECT {self._NODE_COLS} FROM nodes WHERE parent_id IS ?"
        if not include_deleted:
            sql += " AND deleted_at IS NULL"
        sql += " ORDER BY sort_order, id"
        return [self._node(r) for r in self._conn.execute(sql, (parent_id,))]

    def walk(self, parent_id: int | None = None, include_deleted: bool = False):
        """(mélység, Node) párok mélységi sorrendben - a témafa építéséhez."""
        def rec(pid, depth):
            for node in self.children(pid, include_deleted):
                yield depth, node
                if node.is_folder:
                    yield from rec(node.id, depth + 1)
        yield from rec(parent_id, 0)

    def rename(self, node_id: int, title: str) -> None:
        title = title.strip()
        if not title:
            raise StoreError("A cím nem lehet üres.")
        with self._tx():
            self.get_node(node_id)
            self._conn.execute("UPDATE nodes SET title=?, updated_at=? WHERE id=?",
                               (title, _now(), node_id))
            row = self._conn.execute("SELECT html FROM nodes WHERE id=?", (node_id,)).fetchone()
            self._fts_set(node_id, title, html_to_text(row["html"]))

    def _subtree_ids(self, node_id: int) -> list[int]:
        rows = self._conn.execute(
            "WITH RECURSIVE sub(id) AS (SELECT ? UNION ALL "
            "SELECT n.id FROM nodes n JOIN sub ON n.parent_id = sub.id) SELECT id FROM sub",
            (node_id,))
        return [r["id"] for r in rows]

    def move(self, node_id: int, new_parent_id: int | None, index: int | None = None) -> None:
        """Áthelyezés új szülő alá (None = gyökér), a testvérek közt a megadott helyre."""
        with self._tx():
            node = self.get_node(node_id)
            if node.deleted_at is not None:
                raise StoreError("Törölt elem nem helyezhető át.")
            self._require_folder_parent(new_parent_id)
            if new_parent_id is not None and new_parent_id in self._subtree_ids(node_id):
                raise StoreError("Egy mappa nem helyezhető saját magába.")
            siblings = [n.id for n in self.children(new_parent_id) if n.id != node_id]
            pos = len(siblings) if index is None else max(0, min(index, len(siblings)))
            siblings.insert(pos, node_id)
            self._conn.execute("UPDATE nodes SET parent_id=?, updated_at=? WHERE id=?",
                               (new_parent_id, _now(), node_id))
            for order, sid in enumerate(siblings):
                self._conn.execute("UPDATE nodes SET sort_order=? WHERE id=?", (order, sid))

    # ------------------------------------------------------------------
    # Oldalak tartalma, előzmények
    # ------------------------------------------------------------------
    def _require_page(self, node_id: int) -> Node:
        node = self.get_node(node_id)
        if node.kind != "page":
            raise StoreError("Ez az elem mappa, nincs szövege.")
        return node

    def page_html(self, node_id: int) -> str:
        self._require_page(node_id)
        return self._conn.execute("SELECT html FROM nodes WHERE id=?", (node_id,)).fetchone()["html"]

    def save_page(self, node_id: int, html: str) -> bool:
        """Oldal mentése. Előzmény-pillanatkép készül (utolsó MAX_SNAPSHOTS marad).
        Változatlan tartalomnál nem ír semmit; True, ha történt mentés."""
        with self._tx():
            node = self._require_page(node_id)
            if node.deleted_at is not None:
                raise StoreError("Törölt oldal nem menthető.")
            if html == self.page_html(node_id):
                return False
            now = _now()
            self._conn.execute("UPDATE nodes SET html=?, updated_at=? WHERE id=?",
                               (html, now, node_id))
            self._fts_set(node_id, node.title, html_to_text(html))
            self._add_snapshot(node_id, html, now)
        log.debug("Oldal mentve: #%s „%s” (%d bájt)", node_id, node.title, len(html))
        return True

    def _add_snapshot(self, node_id: int, html: str, when: str) -> None:
        self._conn.execute("INSERT INTO snapshots(node_id, html, saved_at) VALUES (?, ?, ?)",
                           (node_id, html, when))
        self._conn.execute(
            "DELETE FROM snapshots WHERE node_id=? AND id NOT IN "
            "(SELECT id FROM snapshots WHERE node_id=? ORDER BY id DESC LIMIT ?)",
            (node_id, node_id, MAX_SNAPSHOTS))

    def snapshots(self, node_id: int) -> list[Snapshot]:
        """Az oldal előzményei, a legújabb elöl."""
        rows = self._conn.execute(
            "SELECT id, node_id, saved_at FROM snapshots WHERE node_id=? ORDER BY id DESC",
            (node_id,))
        return [Snapshot(r["id"], r["node_id"], r["saved_at"]) for r in rows]

    def snapshot_html(self, snapshot_id: int) -> str:
        row = self._conn.execute("SELECT html FROM snapshots WHERE id=?", (snapshot_id,)).fetchone()
        if row is None:
            raise StoreError(f"Nincs ilyen előzmény: {snapshot_id}")
        return row["html"]

    def restore_snapshot(self, snapshot_id: int) -> None:
        """Az oldal visszaállítása egy korábbi állapotra (új mentésként, az előzmény megmarad)."""
        with self._tx():
            row = self._conn.execute(
                "SELECT node_id, html FROM snapshots WHERE id=?", (snapshot_id,)).fetchone()
            if row is None:
                raise StoreError(f"Nincs ilyen előzmény: {snapshot_id}")
            self.save_page(row["node_id"], row["html"])

    # ------------------------------------------------------------------
    # Kuka
    # ------------------------------------------------------------------
    def delete(self, node_id: int) -> None:
        """Törlés a Kukába (az elem és minden alatta lévő), visszaállítható."""
        with self._tx():
            node = self.get_node(node_id)
            if node.deleted_at is not None:
                return
            stamp = _now()
            ids = [i for i in self._subtree_ids(node_id)
                   if self.get_node(i).deleted_at is None]
            self._conn.executemany("UPDATE nodes SET deleted_at=? WHERE id=?",
                                   [(stamp, i) for i in ids])
        log.info("Kukába téve: #%s „%s” (%d elem)", node_id, node.title, len(ids))

    def trash(self) -> list[Node]:
        """A Kuka gyökér-elemei (amiket törölni kellett; az alattuk lévők velük együtt mozognak)."""
        rows = self._conn.execute(
            "SELECT n.id, n.parent_id, n.kind, n.title, n.sort_order, n.created_at, "
            "n.updated_at, n.deleted_at FROM nodes n LEFT JOIN nodes p ON p.id = n.parent_id "
            "WHERE n.deleted_at IS NOT NULL "
            "AND (p.id IS NULL OR p.deleted_at IS NULL OR p.deleted_at != n.deleted_at) "
            "ORDER BY n.deleted_at DESC, n.id")
        return [self._node(r) for r in rows]

    def restore(self, node_id: int) -> None:
        """Visszaállítás a Kukából. Ha az eredeti szülője is törölve van, a gyökérbe kerül."""
        with self._tx():
            node = self.get_node(node_id)
            if node.deleted_at is None:
                return
            ids = [i for i in self._subtree_ids(node_id)
                   if self.get_node(i).deleted_at == node.deleted_at]
            self._conn.executemany("UPDATE nodes SET deleted_at=NULL WHERE id=?",
                                   [(i,) for i in ids])
            log.info("Visszaállítva a Kukából: #%s „%s” (%d elem)", node_id, node.title, len(ids))
            parent_ok = node.parent_id is None or self.get_node(node.parent_id).deleted_at is None
            if not parent_ok:
                self._conn.execute("UPDATE nodes SET parent_id=NULL WHERE id=?", (node_id,))
            self._conn.execute("UPDATE nodes SET sort_order=? WHERE id=?",
                               (self._next_order(node.parent_id if parent_ok else None), node_id))

    def purge(self, node_id: int) -> None:
        """Végleges törlés (csak a Kukában lévő elemre), a teljes részfával és előzményekkel."""
        with self._tx():
            node = self.get_node(node_id)
            if node.deleted_at is None:
                raise StoreError("Csak a Kukában lévő elem törölhető véglegesen.")
            ids = self._subtree_ids(node_id)
            self._conn.executemany("DELETE FROM nodes_fts WHERE rowid=?", [(i,) for i in ids])
            self._conn.execute("DELETE FROM nodes WHERE id=?", (node_id,))   # CASCADE: gyerekek, előzmények
        log.warning("Véglegesen törölve: #%s „%s” (%d elem)", node_id, node.title, len(ids))

    def empty_trash(self) -> None:
        with self._tx():
            for node in self.trash():
                self.purge(node.id)

    def clear_all_rows(self) -> None:
        """Minden oldal, mappa, előzmény, kép és a Kuka törlése (tranzakcióban, VACUUM nélkül)."""
        with self._tx():
            self._conn.execute("DELETE FROM nodes_fts")
            self._conn.execute("DELETE FROM snapshots")
            self._conn.execute("DELETE FROM nodes")          # a gyerekek a CASCADE-del is mennek
            self._conn.execute("DELETE FROM assets")

    def vacuum(self) -> None:
        """A fájl összehúzása: a törölt tartalom ne maradjon a fájlban. Tranzakción kívül hívandó."""
        self._conn.execute("VACUUM")

    def clear_all(self) -> None:
        """Teljes ürítés: minden oldal, mappa, előzmény, kép és a Kuka tartalma végleg törlődik
        (a név és a sémaverzió marad). Nem vonható vissza; a fájl is összehúzódik."""
        self.clear_all_rows()
        self.vacuum()
        log.warning("Az adatbázis tartalma kiürítve: %s", self.path)

    # ------------------------------------------------------------------
    # Képek
    # ------------------------------------------------------------------
    def add_asset(self, name: str, mime: str, data: bytes) -> int:
        """Kép tárolása. Azonos tartalom nem duplikálódik (ellenőrzőösszeg alapján)."""
        return self.add_asset_ex(name, mime, data)[0]

    def add_asset_ex(self, name: str, mime: str, data: bytes) -> tuple[int, bool]:
        """Mint az add_asset, de (id, újonnan_létrejött) párt ad vissza."""
        digest = hashlib.sha256(data).hexdigest()
        with self._tx():
            row = self._conn.execute("SELECT id FROM assets WHERE sha256=?", (digest,)).fetchone()
            if row:
                return row["id"], False
            cur = self._conn.execute(
                "INSERT INTO assets(name, mime, data, sha256, created_at) VALUES (?, ?, ?, ?, ?)",
                (name, mime, data, digest, _now()))
            log.info("Új kép az adatbázisban: %s (%d bájt)", name, len(data))
            return cur.lastrowid, True

    def get_asset(self, asset_id: int) -> Asset:
        row = self._conn.execute(
            "SELECT id, name, mime, data FROM assets WHERE id=?", (asset_id,)).fetchone()
        if row is None:
            raise StoreError(f"Nincs ilyen kép: {asset_id}")
        return Asset(row["id"], row["name"], row["mime"], bytes(row["data"]))

    def remove_unused_assets(self) -> int:
        """Törli azokat a képeket, amikre sem oldal, sem előzmény nem hivatkozik. Darabszámot ad."""
        with self._tx():
            used: set[int] = set()
            for sql in ("SELECT html FROM nodes", "SELECT html FROM snapshots"):
                for row in self._conn.execute(sql):
                    used.update(int(m) for m in _ASSET_REF.findall(row["html"]))
            ids = [r["id"] for r in self._conn.execute("SELECT id FROM assets")]
            unused = [i for i in ids if i not in used]
            self._conn.executemany("DELETE FROM assets WHERE id=?", [(i,) for i in unused])
            return len(unused)

    # ------------------------------------------------------------------
    # Keresés
    # ------------------------------------------------------------------
    def _fts_set(self, node_id: int, title: str, text: str) -> None:
        self._conn.execute("DELETE FROM nodes_fts WHERE rowid=?", (node_id,))
        self._conn.execute("INSERT INTO nodes_fts(rowid, title, text) VALUES (?, ?, ?)",
                           (node_id, title, text))

    def search(self, query: str, limit: int = 50) -> list[SearchHit]:
        """Teljes szöveges keresés (cím + szöveg), ékezetfüggetlen, szókezdet-egyezéssel.
        Minden szónak szerepelnie kell. A Kukában lévő elemek kimaradnak."""
        words = re.findall(r"\w+", query, re.UNICODE)
        if not words:
            return []
        match = " ".join('"' + w.replace('"', '""') + '"*' for w in words)
        rows = self._conn.execute(
            "SELECT n.id AS id, n.title AS title, "
            "snippet(nodes_fts, 1, '[', ']', '…', 12) AS snip "
            "FROM nodes_fts JOIN nodes n ON n.id = nodes_fts.rowid "
            "WHERE nodes_fts MATCH ? AND n.deleted_at IS NULL ORDER BY rank LIMIT ?",
            (match, limit))
        return [SearchHit(r["id"], r["title"], r["snip"]) for r in rows]

    # ------------------------------------------------------------------
    # Mentés másként
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Munka-adatbázis és .db fájlok kapcsolata (betöltés = bemásolás, mentés = kiírás)
    # ------------------------------------------------------------------
    def is_empty(self) -> bool:
        """Nincs benne sem oldal/mappa (a Kukában lévők is számítanak), sem kép."""
        return (self._conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 0
                and self._conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0] == 0)

    def fingerprint(self) -> str:
        """A tartalom ujjlenyomata (fa, szövegek, Kuka, képek; az előzmények és időbélyegek nélkül).
        Két adatbázis akkor azonos tartalmú, ha az ujjlenyomatuk megegyezik."""
        h = hashlib.sha256()
        for row in self._conn.execute(
                "SELECT id, parent_id, kind, title, sort_order, html, deleted_at FROM nodes ORDER BY id"):
            h.update(repr(tuple(row)).encode("utf-8"))
        for row in self._conn.execute("SELECT id, name, mime, sha256 FROM assets ORDER BY id"):
            h.update(repr(tuple(row)).encode("utf-8"))
        return h.hexdigest()

    def mark_synced(self, file=None) -> None:
        """Megjegyzi, hogy a jelenlegi tartalom megegyezik a megadott .db fájléval (betöltés vagy
        mentés után). file=None: nincs fájlhoz kötve (pl. kiürítés után)."""
        with self._tx():
            self.set_meta("synced_fingerprint", self.fingerprint())
            self.set_meta("synced_file", str(file) if file else "")
            self.set_meta("synced_at", _now() if file else "")

    def sync_state(self) -> tuple[str | None, bool]:
        """(a legutóbb betöltött/mentett fájl vagy None, van-e azóta nem mentett változás).
        Üres adatbázis sosem számít nem mentettnek."""
        file = self.get_meta("synced_file") or None
        synced = self.get_meta("synced_fingerprint")
        if synced is None:
            return file, not self.is_empty()
        return file, self.fingerprint() != synced and not self.is_empty()

    def stats(self) -> dict:
        """Számok az Adatbázis információ ablakhoz: oldalak, mappák, Kuka, képek, előzmények, fájlméret."""
        c = self._conn
        one = lambda sql: c.execute(sql).fetchone()[0]  # noqa: E731
        return {
            "pages": one("SELECT COUNT(*) FROM nodes WHERE kind='page' AND deleted_at IS NULL"),
            "folders": one("SELECT COUNT(*) FROM nodes WHERE kind='folder' AND deleted_at IS NULL"),
            "trash": one("SELECT COUNT(*) FROM nodes WHERE deleted_at IS NOT NULL"),
            "assets": one("SELECT COUNT(*) FROM assets"),
            "assets_bytes": one("SELECT COALESCE(SUM(LENGTH(data)), 0) FROM assets"),
            "snapshots": one("SELECT COUNT(*) FROM snapshots"),
            "file_bytes": self.path.stat().st_size if self.path.exists() else 0,
        }

    def sync_info(self) -> dict:
        """A munka-adatbázis és a legutóbb betöltött/mentett .db fájl viszonya."""
        file, unsynced = self.sync_state()
        return {"file": file, "unsynced": unsynced, "at": self.get_meta("synced_at") or None}

    def replace_with(self, source) -> None:
        """A teljes tartalom lecserélése egy másik súgó-adatbázis-fájl tartalmára (betöltés).
        A forrásfájlhoz nem nyúl. A csere atomikus: hiba esetén a jelenlegi tartalom megmarad."""
        source = Path(source)
        if source.resolve() == self.path.resolve():
            raise StoreError("A program saját adatbázisát nem lehet önmagából betölteni.")
        version = self.probe_version(source)
        src = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        try:
            src.backup(self._conn)                  # az egész cél-tartalmat lecseréli, egy tranzakcióban
        finally:
            src.close()
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA journal_mode=DELETE")
        self._migrate(version)
        log.info("Tartalom betöltve a programba: %s (%d bájt)", source, source.stat().st_size)

    @staticmethod
    def is_store_file(path) -> bool:
        """Súgó-adatbázis-e a fájl? Semmit nem módosít és nem hoz létre mellette (csak olvasva,
        immutable módban nyitja)."""
        path = Path(path)
        if not path.is_file():
            return False
        try:
            probe = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        except sqlite3.DatabaseError:
            return False
        try:
            return probe.execute("SELECT 1 FROM meta WHERE key='schema_version'").fetchone() is not None
        except sqlite3.DatabaseError:
            return False
        finally:
            probe.close()

    def backup_to(self, target, *, overwrite: bool = False) -> None:
        """Konzisztens másolat egy fájlba (SQLite backup API).

        Létező fájlt csak overwrite=True esetén ír felül. A mentés előbb egy ideiglenes fájlba
        készül, és csak sikeres befejezés után cseréli a célt: hiba esetén a régi fájl érintetlen."""
        target = Path(target)
        exists = target.exists()
        if exists and not target.is_file():
            raise StoreError(f"A cél nem fájl: {target}")
        if exists and target.resolve() == self.path.resolve():
            raise StoreError("A cél nem lehet maga az aktuális adatbázis.")
        if exists and not overwrite:
            raise StoreError(f"A fájl már létezik: {target}")
        if exists:
            target = target.resolve()                 # szimbolikus linknél a valódi fájlt cseréljük
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(f".{target.name}.mentes-{os.getpid()}.tmp")
        tmp.unlink(missing_ok=True)
        dest = sqlite3.connect(str(tmp))
        try:
            self._conn.backup(dest)
            dest.execute("PRAGMA journal_mode=DELETE")
            dest.close()
            os.replace(tmp, target)                   # atomikus csere
            log.info("Adatbázis mentve: %s → %s%s", self.path, target, " (felülírva)" if exists else "")
        except BaseException:
            try:
                dest.close()
            except sqlite3.Error:
                pass
            tmp.unlink(missing_ok=True)
            raise
