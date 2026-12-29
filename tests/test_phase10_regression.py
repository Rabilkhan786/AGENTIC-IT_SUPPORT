"""Focused offline regression tests for Phase 10 knowledge maintenance."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from it_support.api.dependencies import get_current_employee, get_database_connection
from it_support.conversations import _verify_citations
from it_support.main import app
from it_support.rag import ingestion, retrieval
from langchain_core.documents import Document
from test_phase9a_regression import FakeConnection

DOC_ID = "a" * 64
NEW_DOC_ID = "b" * 64
SIG = "c" * 64
OTHER_SIG = "d" * 64
CHUNK_ID = f"{DOC_ID}#1"
TEXT = "Restart the VPN client and reconnect using SSO."
TEXT_HASH = sha256(TEXT.encode("utf-8")).hexdigest()


def _make_vector(
    *,
    chunk_id: str = CHUNK_ID,
    text: str = TEXT,
    content_hash: str | None = None,
    signature: str = SIG,
    chunk_count: int = 1,
    status: str | None = None,
    file_name: str = "vpn_guide.md",
    file_type: str = "md",
    anchor: str = "Reconnect",
    page_number: int | None = None,
    storage_path: str | None = None,
) -> MagicMock:
    doc_id = chunk_id.split("#", 1)[0]
    meta: dict[str, Any] = {
        "chunk_id": chunk_id,
        "text": text,
        "content_hash": content_hash or sha256(text.encode("utf-8")).hexdigest(),
        "ingestion_signature": signature,
        "chunk_index": int(chunk_id.split("#", 1)[1]),
        "chunk_count": chunk_count,
        "file_name": file_name,
        "file_type": file_type,
        "anchor": anchor,
        "storage_path": storage_path or f"documents/{doc_id}/original",
    }
    if page_number is not None:
        meta["page_number"] = page_number
    if status is not None:
        meta["status"] = status
    return MagicMock(metadata=meta)


def _make_marker(
    *,
    document_id: str = DOC_ID,
    expected_chunk_count: int = 1,
    ingestion_signature: str = SIG,
    state: str = "active",
    superseded_by: str | None = None,
) -> bytes:
    payload: dict[str, Any] = {
        "document_id": document_id,
        "expected_chunk_count": expected_chunk_count,
        "ingestion_signature": ingestion_signature,
        "state": state,
    }
    if superseded_by is not None:
        payload["superseded_by"] = superseded_by
    return json.dumps(payload).encode("utf-8")


def _fake_storage(
    *,
    exists: bool = True,
    marker_bytes: bytes | None = None,
    download_error: Exception | None = None,
) -> tuple[MagicMock, MagicMock]:
    bucket = MagicMock()
    bucket.exists.return_value = exists
    if download_error is not None:
        bucket.download.side_effect = download_error
    elif marker_bytes is not None:
        bucket.download.return_value = marker_bytes
    else:
        bucket.download.side_effect = FileNotFoundError("missing marker")
    storage = MagicMock()
    storage.storage.from_.return_value = bucket
    return storage, bucket


def _make_index(vectors: dict[str, Any], listed_ids: list[str]) -> MagicMock:
    idx = MagicMock()
    idx.fetch.return_value = MagicMock(vectors=vectors)
    idx.list.return_value = [listed_ids]
    return idx


# --- 1. Knowledge Integrity & Eligibility (KB-07..KB-16) ---


def test_source_retrieval_requires_active_valid_publication_marker() -> None:
    """Active marker succeeds; missing, invalid, staged and withdrawn fail closed."""
    vec = _make_vector()
    dense = _make_index({CHUNK_ID: vec}, [CHUNK_ID])
    sparse = _make_index({CHUNK_ID: vec}, [CHUNK_ID])

    storage, _ = _fake_storage(marker_bytes=_make_marker(state="active"))
    with (
        patch.object(retrieval, "get_dense_index", return_value=dense),
        patch.object(retrieval, "get_sparse_index", return_value=sparse),
        patch("it_support.rag.ingestion.get_storage_client", return_value=storage),
    ):
        result = retrieval.get_source_chunks([CHUNK_ID])
    assert result[CHUNK_ID] is not None
    assert result[CHUNK_ID].page_content == TEXT

    bad_markers: list[tuple[bytes | None, Exception | None]] = [
        (None, FileNotFoundError("not found")),
        (b"{not-json", None),
        (_make_marker(state="staged"), None),
        (_make_marker(state="withdrawn"), None),
        (_make_marker(document_id=NEW_DOC_ID, state="active"), None),
        (_make_marker(expected_chunk_count=2, state="active"), None),
        (_make_marker(ingestion_signature=OTHER_SIG, state="active"), None),
    ]
    for marker_bytes, err in bad_markers:
        bad_storage, _ = _fake_storage(marker_bytes=marker_bytes, download_error=err)
        with (
            patch.object(retrieval, "get_dense_index", return_value=dense),
            patch.object(retrieval, "get_sparse_index", return_value=sparse),
            patch(
                "it_support.rag.ingestion.get_storage_client", return_value=bad_storage
            ),
        ):
            assert retrieval.get_source_chunks([CHUNK_ID])[CHUNK_ID] is None


def test_source_retrieval_rejects_index_hash_signature_and_original_mismatches() -> (
    None
):
    """Inconsistent dual indexes, tampered hashes, missing originals and retired status fail closed."""
    storage, _ = _fake_storage(marker_bytes=_make_marker(state="active"))
    good_vec = _make_vector()

    for dense_idx, sparse_idx, stor in (
        (_make_index({CHUNK_ID: good_vec}, [CHUNK_ID]), _make_index({}, []), storage),
        (
            _make_index({CHUNK_ID: _make_vector(content_hash="f" * 64)}, [CHUNK_ID]),
            _make_index({CHUNK_ID: _make_vector(content_hash="f" * 64)}, [CHUNK_ID]),
            storage,
        ),
        (
            _make_index({CHUNK_ID: good_vec}, [CHUNK_ID]),
            _make_index({CHUNK_ID: _make_vector(signature=OTHER_SIG)}, [CHUNK_ID]),
            storage,
        ),
        (
            _make_index({CHUNK_ID: _make_vector(status="retired")}, [CHUNK_ID]),
            _make_index({CHUNK_ID: _make_vector(status="retired")}, [CHUNK_ID]),
            storage,
        ),
        (
            _make_index({CHUNK_ID: good_vec}, [CHUNK_ID]),
            _make_index({CHUNK_ID: good_vec}, [CHUNK_ID]),
            _fake_storage(exists=False, marker_bytes=_make_marker(state="active"))[0],
        ),
    ):
        with (
            patch.object(retrieval, "get_dense_index", return_value=dense_idx),
            patch.object(retrieval, "get_sparse_index", return_value=sparse_idx),
            patch("it_support.rag.ingestion.get_storage_client", return_value=stor),
        ):
            assert retrieval.get_source_chunks([CHUNK_ID])[CHUNK_ID] is None


def test_final_citation_validation_bypasses_stale_turn_cache() -> None:
    """If a source is withdrawn mid-turn, _verify_citations must re-check and reject it."""
    vec = _make_vector()
    dense = _make_index({CHUNK_ID: vec}, [CHUNK_ID])
    sparse = _make_index({CHUNK_ID: vec}, [CHUNK_ID])
    active_storage, bucket = _fake_storage(marker_bytes=_make_marker(state="active"))
    citation = {
        "chunk_id": CHUNK_ID,
        "file_name": "vpn_guide.md",
        "anchor": "Reconnect",
        "page_number": None,
        "content_hash": TEXT_HASH,
    }

    with (
        patch.object(retrieval, "get_dense_index", return_value=dense),
        patch.object(retrieval, "get_sparse_index", return_value=sparse),
        patch(
            "it_support.rag.ingestion.get_storage_client", return_value=active_storage
        ),
        retrieval.reuse_source_verification(),
    ):
        assert retrieval.get_source_chunks([CHUNK_ID])[CHUNK_ID] is not None
        bucket.download.return_value = _make_marker(state="withdrawn")
        assert retrieval.get_source_chunks([CHUNK_ID])[CHUNK_ID] is not None
        verified, ok = _verify_citations([citation])
        assert verified == []
        assert ok is False


def test_reopen_citation_blocks_withdrawn_and_hashless_sources() -> None:
    """GET citation endpoint returns 404 for withdrawn sources and hashless citations."""
    conv_id = uuid4()
    cit_id = uuid4()
    withdrawn_storage, _ = _fake_storage(marker_bytes=_make_marker(state="withdrawn"))
    idx = _make_index({CHUNK_ID: _make_vector()}, [CHUNK_ID])

    app.dependency_overrides[get_current_employee] = lambda: {
        "employee_id": str(uuid4()),
        "role": "employee",
    }
    try:
        client = TestClient(app)
        app.dependency_overrides[get_database_connection] = lambda: FakeConnection(
            [
                {
                    "id": cit_id,
                    "source_kind": "kb",
                    "title": "vpn_guide.md",
                    "chunk_id": CHUNK_ID,
                    "source_url": None,
                    "anchor": "Reconnect",
                    "page_number": None,
                    "content_hash": TEXT_HASH,
                }
            ]
        )
        with (
            patch.object(retrieval, "get_dense_index", return_value=idx),
            patch.object(retrieval, "get_sparse_index", return_value=idx),
            patch(
                "it_support.rag.ingestion.get_storage_client",
                return_value=withdrawn_storage,
            ),
        ):
            assert (
                client.get(f"/conversations/{conv_id}/citations/{cit_id}").status_code
                == 404
            )

        app.dependency_overrides[get_database_connection] = lambda: FakeConnection(
            [
                {
                    "id": cit_id,
                    "source_kind": "kb",
                    "title": "vpn_guide.md",
                    "chunk_id": CHUNK_ID,
                    "source_url": None,
                    "anchor": "Reconnect",
                    "page_number": None,
                    "content_hash": None,
                }
            ]
        )
        assert (
            client.get(f"/conversations/{conv_id}/citations/{cit_id}").status_code
            == 404
        )
    finally:
        app.dependency_overrides.clear()


# --- 2. Replacement, Withdrawal & Reconciliation (KB-12..16, DB-02, AC-17) ---


def test_ingest_stages_verifies_then_activates_and_blocks_signature_mismatch(
    tmp_path: Path,
) -> None:
    """ingest_source writes staged -> verifies -> active; blocks changed settings on same digest."""
    doc_file = tmp_path / "guide.md"
    doc_file.write_text("# VPN\n\nRestart the VPN client.", encoding="utf-8")
    doc_id = sha256(doc_file.read_bytes()).hexdigest()
    sig = ingestion.build_ingestion_signature()
    chunk_text = "Restart the VPN client."
    doc = Document(
        page_content=chunk_text,
        metadata={"file_name": "guide.md", "file_type": "md", "anchor": "VPN"},
    )
    uploaded_states: list[str] = []
    bucket = MagicMock()
    bucket.download.side_effect = FileNotFoundError("no marker")
    bucket.exists.side_effect = [False, True]

    def _capture_upload(path: str, payload: bytes, opts: dict[str, Any]) -> None:
        del opts
        if path.endswith("publication.json"):
            uploaded_states.append(json.loads(payload.decode("utf-8"))["state"])

    bucket.upload.side_effect = _capture_upload
    storage = MagicMock()
    storage.storage.from_.return_value = bucket

    chunk_id = f"{doc_id}#1"
    vec = _make_vector(
        chunk_id=chunk_id,
        text=chunk_text,
        signature=sig,
        file_name="guide.md",
        anchor="VPN",
    )
    dense_idx = MagicMock()
    dense_idx.list.side_effect = [[], [[chunk_id]]]
    dense_idx.fetch.return_value = MagicMock(vectors={chunk_id: vec})
    sparse_idx = MagicMock()
    sparse_idx.list.side_effect = [[], [[chunk_id]]]
    sparse_idx.fetch.return_value = MagicMock(vectors={chunk_id: vec})

    with (
        patch.object(ingestion, "load_document", return_value=[doc]),
        patch.object(ingestion, "chunk_document", return_value=[doc]),
        patch.object(ingestion, "get_dense_index", return_value=dense_idx),
        patch.object(ingestion, "get_sparse_index", return_value=sparse_idx),
        patch.object(ingestion, "get_dense_store", return_value=MagicMock()),
        patch.object(ingestion, "get_sparse_store", return_value=MagicMock()),
        patch.object(ingestion, "get_storage_client", return_value=storage),
    ):
        res = ingestion.ingest_source(doc_file)
    assert res["status"] == "indexed"
    assert uploaded_states == ["staged", "active"]

    bucket.download.side_effect = None
    bucket.download.return_value = _make_marker(
        document_id=doc_id, ingestion_signature=OTHER_SIG, state="active"
    )
    dense_idx.list.side_effect = [[]]
    sparse_idx.list.side_effect = [[]]
    with (
        patch.object(ingestion, "load_document", return_value=[doc]),
        patch.object(ingestion, "chunk_document", return_value=[doc]),
        patch.object(ingestion, "get_dense_index", return_value=dense_idx),
        patch.object(ingestion, "get_sparse_index", return_value=sparse_idx),
        patch.object(ingestion, "get_dense_store", return_value=MagicMock()),
        patch.object(ingestion, "get_sparse_store", return_value=MagicMock()),
        patch.object(ingestion, "get_storage_client", return_value=storage),
        pytest.raises(ValueError, match="signature mismatch"),
    ):
        ingestion.ingest_source(doc_file)


def test_replace_source_activates_new_then_retires_old_and_preserves_old_on_failure(
    tmp_path: Path,
) -> None:
    """Successful replacement retires old source; failed replacement preserves old active marker."""
    new_file = tmp_path / "guide_v2.md"
    new_file.write_text("# VPN v2\n\nNew approved steps.", encoding="utf-8")
    new_id = sha256(new_file.read_bytes()).hexdigest()
    events: list[tuple[str, str, str | None]] = []

    def _fake_read(doc_id: str, bucket: Any | None = None) -> dict[str, Any] | None:
        del bucket
        if doc_id == DOC_ID:
            return {
                "document_id": DOC_ID,
                "expected_chunk_count": 1,
                "ingestion_signature": SIG,
                "state": "active",
            }
        return None

    def _fake_write(
        doc_id: str,
        *,
        expected_chunk_count: int,
        ingestion_signature: str,
        state: str,
        superseded_by: str | None = None,
        bucket: Any | None = None,
    ) -> dict[str, Any]:
        del expected_chunk_count, ingestion_signature, bucket
        events.append((doc_id, state, superseded_by))
        return {"document_id": doc_id, "state": state}

    storage, _ = _fake_storage(marker_bytes=_make_marker(state="active"))
    with (
        patch.object(ingestion, "get_storage_client", return_value=storage),
        patch.object(ingestion, "read_publication_marker", side_effect=_fake_read),
        patch.object(ingestion, "write_publication_marker", side_effect=_fake_write),
        patch.object(
            ingestion,
            "ingest_source",
            return_value={
                "document_id": new_id,
                "storage_path": f"documents/{new_id}/original",
                "chunk_count": 1,
                "ingestion_signature": SIG,
                "status": "staged",
            },
        ),
    ):
        res = ingestion.replace_source(DOC_ID, new_file)

    assert res["status"] == "replaced"
    assert res["old_retired"] is True
    assert events == [(new_id, "active", None), (DOC_ID, "withdrawn", new_id)]

    events.clear()
    with (
        patch.object(ingestion, "get_storage_client", return_value=storage),
        patch.object(ingestion, "read_publication_marker", side_effect=_fake_read),
        patch.object(ingestion, "write_publication_marker", side_effect=_fake_write),
        patch.object(
            ingestion, "ingest_source", side_effect=RuntimeError("partial failure")
        ),
        pytest.raises(RuntimeError, match="partial failure"),
    ):
        ingestion.replace_source(DOC_ID, new_file)
    assert events == []

    same_file = tmp_path / "same.md"
    same_file.write_text("same", encoding="utf-8")
    same_id = sha256(same_file.read_bytes()).hexdigest()
    with (
        patch.object(ingestion, "get_storage_client", return_value=storage),
        patch.object(
            ingestion,
            "read_publication_marker",
            return_value={
                "document_id": same_id,
                "expected_chunk_count": 1,
                "ingestion_signature": OTHER_SIG,
                "state": "active",
            },
        ),
        pytest.raises(ValueError, match="same-ID"),
    ):
        ingestion.replace_source(same_id, same_file)


def test_withdraw_source_marks_ineligible_before_deleting_vectors() -> None:
    """withdraw_source writes state='withdrawn' BEFORE calling vector store delete."""
    order: list[str] = []
    storage, bucket = _fake_storage(marker_bytes=_make_marker(state="active"))

    def _capture_upload(path: str, payload: bytes, opts: dict[str, Any]) -> None:
        del path, opts
        order.append(f"marker:{json.loads(payload.decode('utf-8'))['state']}")

    bucket.upload.side_effect = _capture_upload
    dense_idx = MagicMock()
    dense_idx.list.side_effect = [[[CHUNK_ID]], []]
    sparse_idx = MagicMock()
    sparse_idx.list.side_effect = [[[CHUNK_ID]], []]
    dense_store = MagicMock()
    dense_store.delete.side_effect = lambda **kw: order.append("delete:dense")
    sparse_store = MagicMock()
    sparse_store.delete.side_effect = lambda **kw: order.append("delete:sparse")

    with (
        patch.object(ingestion, "get_storage_client", return_value=storage),
        patch.object(ingestion, "get_dense_index", return_value=dense_idx),
        patch.object(ingestion, "get_sparse_index", return_value=sparse_idx),
        patch.object(ingestion, "get_dense_store", return_value=dense_store),
        patch.object(ingestion, "get_sparse_store", return_value=sparse_store),
    ):
        res = ingestion.withdraw_source(DOC_ID, delete_vectors=True)

    assert res["state"] == "withdrawn"
    assert res["vectors_deleted"] is True
    assert order == ["marker:withdrawn", "delete:dense", "delete:sparse"]


def test_reconcile_source_reports_inconsistencies_without_mutating() -> None:
    """reconcile_source diagnoses partial index or withdrawn leftover vectors cleanly."""
    storage, bucket = _fake_storage(
        exists=False, marker_bytes=_make_marker(state="withdrawn")
    )
    with (
        patch.object(ingestion, "get_storage_client", return_value=storage),
        patch.object(
            ingestion, "get_dense_index", return_value=_make_index({}, [CHUNK_ID])
        ),
        patch.object(ingestion, "get_sparse_index", return_value=_make_index({}, [])),
    ):
        report = ingestion.reconcile_source(DOC_ID)

    assert report["consistent"] is False
    assert report["eligible"] is False
    assert "missing_original" in report["issues"]
    assert "index_id_mismatch" in report["issues"]
    assert "withdrawn_vectors_remaining" in report["issues"]
    assert bucket.upload.call_count == 0
