import io
import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from uuid import uuid4

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

# Never write to an operator's database or configured webhook when running this suite.
temp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE=str(Path(temp.name) / "history.sqlite"),
    WEBHOOK_URL="",
    RTSP_URL="",
    CONFIDENCE="0.55",
)
from api import main

client = TestClient(main.app)
order = {
    "id": "PC-327",
    "supplier": "Fornecedor de teste",
    "items": [{"sku": "P", "quantity": 2}, {"sku": "M", "quantity": 1}],
}


def photo(count, close=False):
    """Simple in-memory geometric fixtures exercise the ONNX model, without stored photos."""
    a = np.full((320, 320, 3), 58, dtype=np.uint8)
    for i in range(count):
        x = 10 + (i % 4) * 78
        y = 15 + i // 4 * 100
        a[y : y + 76, x : x + 61] = [175, 126, 81]
        a[y + 67 : y + 76, x : x + 61] = [83, 57, 35]
        a[y + 28 : y + 37, x : x + 61] = [160, 107, 63]
        a[y + 5 : y + 20, x + 4 : x + 20] = 245
    output = io.BytesIO()
    if close:
        a = a[:104, :84]
    Image.fromarray(a).save(output, format="PNG")
    return output.getvalue()


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "db_path", tmp_path / "audit.sqlite")
    main.initialize()
    monkeypatch.setattr(main, "local_url", "http://127.0.0.1:0/disabled")


def inspect(photo_bytes, session=None, source="upload", purchase=order):
    data = {
        "source": source,
        "order": json.dumps(purchase),
        "session": str(session or uuid4()),
    }
    return client.post(
        "/api/inspect",
        data=data,
        files={"image": ("foto.png", photo_bytes, "image/png")},
    )


def test_orders():
    assert client.get("/api/orders").json() == []
    for _ in range(2):
        assert client.post("/api/orders", json=order).status_code == 201
    assert (
        client.post("/api/orders", json={**order, "supplier": "Outro"}).status_code
        == 409
    )
    assert client.get("/api/orders").json() == [order]
    assert client.get("/api/history").json() == []


@pytest.mark.parametrize("count", [0, 1, 2, 3, 4, 7, 10, 12])
def test_reconciliation(count):
    result = inspect(photo(count)).json()
    assert result["counted"] == len(result["boxes"]) == count
    assert result["expected"] == 3 and result["delta"] == count - 3
    assert result["status"] == ("approved" if count == 3 else "mismatch")
    for b in result["boxes"]:
        assert 0 <= b["x"] < b["x"] + b["w"] <= 1.000001
        assert 0 <= b["y"] < b["y"] + b["h"] <= 1.000001
    assert result["event"]["delivered"] is False
    assert client.get("/api/history").json() == [result["event"]]


def test_closeup():
    assert inspect(photo(1, close=True)).json()["counted"] == 1


@pytest.mark.parametrize("source", ["webcam", "rtsp"])
def test_stability(source):
    session = uuid4()
    frames = [2, 2, 1, 2, 2, 2, 2, 3, 3, 3, 3]
    results = [inspect(photo(n), session, source).json() for n in frames]
    assert [r["stable"] for r in results] == [False] * 5 + [
        True,
        True,
        False,
        False,
        True,
        True,
    ]
    assert [r["delta"] for r in results if r["event"]] == [-1, 0]
    assert len(client.get("/api/history").json()) == 2


def test_bad_inputs():
    for bad in (True, 0, -1, 1.2, "4"):
        invalid = {**order, "items": [{"sku": "P", "quantity": bad}]}
        assert inspect(photo(1), purchase=invalid).status_code == 422
    assert inspect(b"broken").status_code == 422
    assert inspect(b"x" * (main.max_bytes + 1)).status_code == 413
    assert inspect(photo(1), source="invalid").status_code == 422
    assert client.get("/api/rtsp").status_code == 503
    assert client.get("/api/history").json() == []


def test_webhook_and_deduplication(monkeypatch):
    events = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            events.append(
                json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            )
            self.send_response(204 if len(events) == 1 else 503)
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Receiver) as server:
        monkeypatch.setattr(
            main, "external_url", f"http://127.0.0.1:{server.server_port}/events"
        )
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            session = uuid4()
            first = inspect(photo(2), session).json()["event"]
            assert (
                first["http"] == 204
                and first["delivered"]
                and first["target"] == "external"
            )
            assert inspect(photo(2), session).json()["event"] is None
            second = inspect(photo(3), session).json()["event"]
            assert not second["delivered"] and second["http"] == 503
            assert [e["delta"] for e in events] == [-1, 0]
            assert all("image" not in e and "boxes" not in e for e in events)
        finally:
            server.shutdown()
            worker.join()


def test_review_is_independent_of_reconciliation(monkeypatch):
    boxes = [
        {"x": 0.15, "y": 0.1, "w": 0.25, "h": 0.25, "confidence": 0.61},
        {"x": 0.45, "y": 0.15, "w": 0.05, "h": 0.09, "confidence": 0.91},
        {"x": 0.6, "y": 0.1, "w": 0.4, "h": 0.25, "confidence": 0.90},
    ]
    monkeypatch.setattr(main, "detect", lambda image: (boxes, 1))
    result = inspect(photo(3)).json()
    assert result["status"] == "approved"
    assert [b["review"] for b in result["boxes"]] == ["weak", "small", "edge"]
    assert result["review_count"] == result["event"]["review_count"] == 3
    assert result["event"]["review_recommended"] is True
    assert "boxes" not in result["event"]


def test_empty_frame_recommends_review():
    result = inspect(photo(0)).json()
    assert result["review_count"] == 0 and result["review_recommended"]
    assert not inspect(photo(3)).json()["review_recommended"]


def test_local_audit_without_events(tmp_path):
    from api.training.audit import audit

    (tmp_path / "doze.png").write_bytes(photo(2))
    (tmp_path / "vazia.png").write_bytes(photo(0))
    manifest = tmp_path / "fotos.csv"
    header = "arquivo,caixas,condicao\n"
    manifest.write_text(header + "doze.png,3,dia\nvazia.png,0,dia\n")
    result = audit(manifest)
    assert result["resumo"]["dia"] == {
        "fotos": 2,
        "exatas": 1,
        "erro_absoluto_medio": 0.5,
        "vies": -0.5,
    }
    assert client.get("/api/history").json() == []
    manifest.write_text(header + "doze.png,-3,dia\n")
    with pytest.raises(ValueError, match="Linha 2"):
        audit(manifest)


def test_only_one_match_per_annotation():
    from api.training.evaluate import compare

    box = {"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2, "confidence": 0.9}
    assert compare([box, box], [[0.1, 0.1, 0.3, 0.3]]) == [0]
    assert not compare([box], [[0.5, 0.5, 0.6, 0.6]])


def test_merge_distinguishes_views_and_neighbors():
    from api.detector import merge

    left = [0.85, 0.01, 0.11, 0.18, 0.29]
    right = [0.85, 0.15, 0.11, 0.32, 0.29]
    empty = np.empty((0, 5))
    pair = merge(np.array([left, right]), empty)
    repeated = merge(np.array([left, left]), empty)
    confirmed = merge(np.array([left]), np.array([left]))
    assert len(pair) == 2 and len(repeated) == len(confirmed) == 1
    assert repeated[0][0] == pair[0][0] < confirmed[0][0]
