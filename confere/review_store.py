"""Histórico de revisão local separado do manifesto imutável."""

import os
import sqlite3
import stat
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from uuid import uuid4

from confere.domain.contracts import Review, ReviewDecision

MAX_EVENTS = 40_000
MAX_EVENT_BYTES = 8 * 1024 * 1024
APP_ID = 0x434F4E46  # CONF


class ReviewConflict(ValueError):
    """A decisão exibida não é mais a última."""


class ReviewLimit(ValueError):
    """O histórico excede o orçamento local."""


def _private_database(path: Path) -> bool:
    """Cria arquivo privado ou valida o existente em diretório local confiável."""
    if path.suffix.lower() not in (".sqlite", ".sqlite3", ".db"):
        raise ValueError("arquivo de revisão deve ser SQLite")
    parent = path.parent.lstat()
    if (
        not stat.S_ISDIR(parent.st_mode)
        or parent.st_uid != os.geteuid()
        or stat.S_IMODE(parent.st_mode) & 0o077
    ):
        raise ValueError("diretório de revisão deve ser privado (0700)")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        info = path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) & 0o077
            or info.st_nlink != 1
        ):
            raise ValueError("banco de revisão deve ser privado e regular") from None
        return False
    else:
        os.close(fd)
        return True


class ReviewStore:
    def __init__(
        self,
        run_id: str,
        manifest_hash: str,
        result_ids: set[str],
        path: Path | None = None,
        *,
        max_db_bytes: int | None = None,
        bound_report_hash: str | None = None,
    ):
        self.run_id = run_id
        self.manifest_hash = manifest_hash
        self.result_ids = frozenset(result_ids)
        self.persistent = path is not None
        self.lock = RLock()
        fresh = path is None or _private_database(path)
        if path is not None and max_db_bytes is not None and path.stat().st_size > max_db_bytes:
            raise ReviewLimit("banco excede orçamento local")
        self.db = sqlite3.connect(
            ":memory:" if path is None else str(path),
            check_same_thread=False,
            isolation_level=None,
            timeout=2,
        )
        try:
            self.db.execute("PRAGMA trusted_schema=OFF")
            if max_db_bytes is not None:
                page_size = self.db.execute("PRAGMA page_size").fetchone()[0]
                limit = max_db_bytes // page_size
                actual = self.db.execute(f"PRAGMA max_page_count={limit}").fetchone()[0]
                if not 1 <= actual <= limit:
                    raise ReviewLimit("banco excede orçamento local")
            if fresh:
                self.db.executescript(f"""
                    BEGIN;
                    PRAGMA application_id={APP_ID};
                    PRAGMA user_version=1;
                    CREATE TABLE events (
                        seq INTEGER PRIMARY KEY,
                        manifest_hash TEXT NOT NULL,
                        result_id TEXT NOT NULL,
                        review_id TEXT NOT NULL UNIQUE,
                        payload TEXT NOT NULL
                    );
                    CREATE INDEX events_lookup ON events(manifest_hash,result_id,seq);
                    COMMIT;
                """)
            if (
                self.db.execute("PRAGMA application_id").fetchone()[0] != APP_ID
                or self.db.execute("PRAGMA user_version").fetchone()[0] != 1
            ):
                raise ValueError("banco não pertence ao histórico Confere v1")
            if bound_report_hash is not None:
                self._bind_run(bound_report_hash, fresh=fresh)
            self.events()  # validar associação e limites antes de iniciar interface
        except BaseException:
            self.db.close()
            raise

    def _bind_run(self, report_hash: str, *, fresh: bool) -> None:
        """Um banco da bancada pertence a uma única execução, mesmo sem decisões."""
        expected = (self.run_id, self.manifest_hash, report_hash)
        if fresh:
            self.db.execute(
                "CREATE TABLE run_binding (id INTEGER PRIMARY KEY CHECK(id=1), "
                "run_id TEXT NOT NULL, manifest_hash TEXT NOT NULL, report_hash TEXT NOT NULL)"
            )
            self.db.execute("INSERT INTO run_binding VALUES(1,?,?,?)", expected)
        if self.db.execute("PRAGMA integrity_check(1)").fetchone() != ("ok",):
            raise ValueError("histórico inconsistente")
        if not self.db.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='run_binding'"
        ).fetchone():
            raise ValueError("histórico sem vínculo de execução")
        row = self.db.execute(
            "SELECT run_id,manifest_hash,report_hash FROM run_binding WHERE id=1"
        ).fetchone()
        if (
            row != expected
            or self.db.execute(
                "SELECT 1 FROM events WHERE manifest_hash<>? LIMIT 1", (self.manifest_hash,)
            ).fetchone()
        ):
            raise ValueError("histórico incompatível com execução")

    def close(self) -> None:
        with self.lock:
            self.db.close()

    def _decode(self, row: tuple[str, str, str]) -> Review:
        json_text, result_id, review_id = row
        item = Review.model_validate_json(json_text)
        if (
            item.run_id != self.run_id
            or item.result_id != result_id
            or item.review_id != review_id
            or result_id not in self.result_ids
        ):
            raise ValueError("evento incompatível com manifesto")
        return item

    def _budget(self) -> tuple[int, int]:
        count, size = self.db.execute(
            """SELECT COUNT(*), COALESCE(SUM(length(CAST(payload AS BLOB))),0)
               FROM events WHERE manifest_hash=?""",
            (self.manifest_hash,),
        ).fetchone()
        if count > MAX_EVENTS or size > MAX_EVENT_BYTES:
            raise ReviewLimit("histórico excede orçamento local")
        return count, size

    def events(self) -> tuple[Review, ...]:
        with self.lock:
            self._budget()
            rows = self.db.execute(
                """SELECT payload,result_id,review_id FROM events
                   WHERE manifest_hash=? ORDER BY seq LIMIT ?""",
                (self.manifest_hash, MAX_EVENTS + 1),
            ).fetchall()
            if len(rows) > MAX_EVENTS:
                raise ReviewLimit("histórico excede orçamento local")
            return tuple(self._decode(row) for row in rows)

    def latest(self) -> dict[str, Review]:
        with self.lock:
            self._budget()
            rows = self.db.execute(
                """SELECT payload,result_id,review_id FROM events WHERE manifest_hash=?
                   AND seq IN (SELECT MAX(seq) FROM events WHERE manifest_hash=?
                               GROUP BY result_id)""",
                (self.manifest_hash, self.manifest_hash),
            )
            return {row[1]: self._decode(row) for row in rows}

    def history(self, result_id: str, page: int, size: int = 10) -> tuple[int, tuple[Review, ...]]:
        if result_id not in self.result_ids:
            raise ValueError("resultado desconhecido")
        with self.lock:
            self._budget()
            count = self.db.execute(
                "SELECT COUNT(*) FROM events WHERE manifest_hash=? AND result_id=?",
                (self.manifest_hash, result_id),
            ).fetchone()[0]
            rows = self.db.execute(
                """SELECT payload,result_id,review_id FROM events
                   WHERE manifest_hash=? AND result_id=? ORDER BY seq DESC LIMIT ? OFFSET ?""",
                (self.manifest_hash, result_id, size, (page - 1) * size),
            )
            return count, tuple(self._decode(row) for row in rows)

    def add(
        self,
        result_id: str,
        decision: ReviewDecision,
        note: str | None,
        expected_review_id: str | None,
    ) -> Review:
        if result_id not in self.result_ids:
            raise ValueError("resultado desconhecido")
        event = Review(
            review_id=uuid4().hex,
            run_id=self.run_id,
            result_id=result_id,
            created_at=datetime.now(UTC),
            decision=decision,
            note=note,
        )
        raw = event.model_dump_json()
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                latest = self.db.execute(
                    """SELECT review_id FROM events WHERE manifest_hash=? AND result_id=?
                       ORDER BY seq DESC LIMIT 1""",
                    (self.manifest_hash, result_id),
                ).fetchone()
                if (latest[0] if latest else None) != expected_review_id:
                    raise ReviewConflict("decisão mais recente mudou")
                count, used = self._budget()
                if count >= MAX_EVENTS or used + len(raw.encode()) > MAX_EVENT_BYTES:
                    raise ReviewLimit("histórico excede orçamento local")
                self.db.execute(
                    "INSERT INTO events(manifest_hash,result_id,review_id,payload) VALUES(?,?,?,?)",
                    (self.manifest_hash, result_id, event.review_id, raw),
                )
                self.db.execute("COMMIT")
            except BaseException:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise
        return event
