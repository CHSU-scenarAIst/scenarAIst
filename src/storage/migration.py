"""One-time SQLiteVec to Qdrant Local migration. SQL is read-only and isolated here."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sqlite3
import struct
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient, models


def migrate(source: Path, target: Path, vector_size: int, batch_size: int = 100) -> dict[str, Any]:
    """Back up the source database and idempotently copy active SQLiteVec collections."""
    source = source.expanduser().resolve()
    target = target.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if batch_size < 1 or vector_size < 1:
        raise ValueError("batch_size и vector_size должны быть положительными.")
    backup = source.with_name(
        f"{source.stem}.backup-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S-%f')}{source.suffix}"
    )
    shutil.copy2(source, backup)
    with sqlite3.connect(backup) as check:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Резервная копия SQLite не прошла проверку целостности.")

    connection = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    target.mkdir(parents=True, exist_ok=True)
    client = QdrantClient(path=str(target))
    results: list[dict[str, Any]] = []
    try:
        meta = connection.execute(
            "SELECT collection_path, current_hash, active_table_name FROM collection_meta"
        ).fetchall()
        manifest_path = target.with_name(f"{target.name}.index.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {
            "version": 1, "collections": {}
        }
        for item in meta:
            table = str(item["active_table_name"])
            if not table.replace("_", "").isalnum():
                raise ValueError(f"Недопустимое имя таблицы: {table}")
            columns = {row["name"] for row in connection.execute(f'PRAGMA table_info("{table}")')}
            if not {"text", "metadata", "text_embedding"} <= columns:
                raise ValueError(f"Неизвестная схема SQLiteVec: {table}")
            count = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            if not client.collection_exists(table):
                client.create_collection(
                    collection_name=table,
                    vectors_config=models.VectorParams(size=vector_size, distance=models.Distance.EUCLID),
                )
            elif client.get_collection(table).config.params.vectors.size != vector_size:
                raise ValueError(f"Несовпадение размерности в коллекции {table}")
            migrated = 0
            cursor = connection.execute(
                f'SELECT rowid, text, metadata, text_embedding FROM "{table}" ORDER BY rowid'
            )
            while rows := cursor.fetchmany(batch_size):
                points = []
                for row in rows:
                    blob = bytes(row["text_embedding"])
                    if not blob or len(blob) % 4:
                        raise ValueError(f"Некорректный вектор у rowid={row['rowid']}")
                    vector = list(struct.unpack(f"={len(blob) // 4}f", blob))
                    if len(vector) != vector_size or not all(math.isfinite(x) for x in vector):
                        raise ValueError(f"Некорректный вектор у rowid={row['rowid']}")
                    metadata = json.loads(row["metadata"]) if row["metadata"] else {}
                    points.append(models.PointStruct(
                        id=int(row["rowid"]), vector=vector,
                        payload={"page_content": row["text"], "metadata": metadata},
                    ))
                client.upsert(collection_name=table, points=points, wait=True)
                migrated += len(points)
                restored = client.retrieve(
                    collection_name=table, ids=[point.id for point in points],
                    with_payload=True, with_vectors=True,
                )
                if len(restored) != len(points):
                    raise RuntimeError(f"Проверка пакета не пройдена: {table}")
                for point, expected in zip(restored, points, strict=True):
                    vector = point.vector
                    if isinstance(vector, dict):
                        vector = next(iter(vector.values()))
                    if vector is None or any(
                        not math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)
                        for a, b in zip(vector, expected.vector, strict=True)
                    ):
                        raise RuntimeError(f"Проверка вектора не пройдена: {point.id}")
                    if (point.payload or {}).get("page_content") != expected.payload["page_content"]:
                        raise RuntimeError(f"Проверка текста не пройдена: {point.id}")
                    if (point.payload or {}).get("metadata") != expected.payload["metadata"]:
                        raise RuntimeError(f"Проверка метаданных не пройдена: {point.id}")
            actual = client.count(collection_name=table, exact=True).count
            if migrated != count or actual != count:
                raise RuntimeError(f"Количество записей не совпало в {table}: SQLite={count}, Qdrant={actual}")
            manifest["collections"][str(item["collection_path"])] = {
                "current_hash": str(item["current_hash"]), "collection_name": table,
                "document_count": count, "source_path": str(item["collection_path"]),
            }
            results.append({"table": table, "source_count": count, "migrated_count": migrated})
        temporary = manifest_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(manifest_path)
    finally:
        client.close()
        connection.close()
    return {"source": str(source), "backup": str(backup), "target": str(target), "collections": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="SQLiteVec → Qdrant Local")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--dim", type=int, required=True)
    parser.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args()
    print(json.dumps(migrate(args.source, args.target, args.dim, args.batch_size), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
