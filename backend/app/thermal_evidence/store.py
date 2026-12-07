"""热像依据子域的文档存储。

复用主工作台的 SQLite 数据库文件（由 WORKBENCH_DB 指定），但使用独立的
``te_docs`` 集合表，避免侵入通用 18 模块的 ``modules`` 表。每个集合是一组
以业务 id 为主键的 JSON 文档，写入即落盘，进程重启后仍在。
"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from app.thermal_evidence.seed import SEED_DOCS


def default_db_path() -> Path:
    """与 app.store.Store 使用同一个数据库位置，可用 THERMAL_EVIDENCE_DB 单独覆盖。"""
    raw = os.environ.get("THERMAL_EVIDENCE_DB") or os.environ.get("WORKBENCH_DB")
    return Path(raw) if raw else Path("runtime/workbench.sqlite3")


class ThermalEvidenceStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()
        self.seed()

    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def init_schema(self) -> None:
        with closing(self.connect()) as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS te_docs (
                    collection TEXT NOT NULL,
                    doc_id     TEXT NOT NULL,
                    payload    TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (collection, doc_id)
                )
                """
            )
            db.commit()

    def seed(self) -> None:
        """按固定主键插入示例文档；已存在的文档保留运行期状态（如签收/退回）。"""
        now = datetime.now().isoformat(timespec="seconds")
        with closing(self.connect()) as db:
            for collection, docs in SEED_DOCS.items():
                for doc in docs:
                    db.execute(
                        "INSERT OR IGNORE INTO te_docs(collection, doc_id, payload, updated_at) "
                        "VALUES (?, ?, ?, ?)",
                        (
                            collection,
                            str(doc["id"]),
                            json.dumps(doc, ensure_ascii=False),
                            str(doc.get("updated_at") or now),
                        ),
                    )
            db.commit()

    def reset(self) -> None:
        """清空子域集合并重新播种，供测试与演示回放使用。"""
        with closing(self.connect()) as db:
            db.execute("DELETE FROM te_docs")
            db.commit()
        self.seed()

    def list(self, collection: str) -> list[dict[str, Any]]:
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT payload FROM te_docs WHERE collection = ? ORDER BY doc_id",
                (collection,),
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def get(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT payload FROM te_docs WHERE collection = ? AND doc_id = ?",
                (collection, str(doc_id)),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def put(self, collection: str, doc: dict[str, Any]) -> None:
        self.put_many([(collection, doc)])

    def put_many(self, updates: Iterable[tuple[str, dict[str, Any]]]) -> None:
        """在一个事务里更新多个集合文档（审计决定同时改申请与依据）。"""
        now = datetime.now().isoformat(timespec="seconds")
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            for collection, doc in updates:
                db.execute(
                    "INSERT INTO te_docs(collection, doc_id, payload, updated_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(collection, doc_id) DO UPDATE SET payload=excluded.payload, "
                    "updated_at=excluded.updated_at",
                    (
                        collection,
                        str(doc["id"]),
                        json.dumps(doc, ensure_ascii=False),
                        str(doc.get("updated_at") or now),
                    ),
                )
            db.commit()


# 进程级单例：路由与服务默认共用。测试可自行构造 ThermalEvidenceStore(临时路径)。
te_store = ThermalEvidenceStore()
