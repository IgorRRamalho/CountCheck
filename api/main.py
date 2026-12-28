import io
import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal
from uuid import UUID, uuid4

import cv2
import httpx
from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .detector import detect, threshold

app = FastAPI(title="CountCheck", version="1.0")
db_path = Path(os.getenv("DATABASE", "countcheck.sqlite"))
external_url = os.getenv("WEBHOOK_URL", "").strip()
local_url = "http://127.0.0.1:8000/internal/events"
rtsp_url = os.getenv("RTSP_URL", "").strip()
frame_lock = Lock()
max_bytes = 8 * 1024 * 1024


def initialize():
    with closing(sqlite3.connect(db_path)) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS orders (
              id TEXT PRIMARY KEY, json TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS readings (
              session TEXT PRIMARY KEY, fingerprint TEXT, streak INTEGER, last_sent TEXT, updated INTEGER);
            CREATE TABLE IF NOT EXISTS events (
              id TEXT PRIMARY KEY, json TEXT NOT NULL);
        """)


initialize()


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sku: str = Field(min_length=1, max_length=80)
    quantity: int = Field(strict=True, ge=1, le=9999)


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,32}$")
    supplier: str = Field(min_length=1, max_length=80)
    items: list[Item] = Field(min_length=1, max_length=100)


@app.get("/api/health")
def health():
    return {
        "detector": "CountCheck • ONNX",
        "threshold": threshold,
        "webhook": "external" if external_url else "local",
        "rtsp": bool(rtsp_url),
    }


@app.post("/internal/events", status_code=204)
async def receive_event(event: dict):
    if event.get("status") not in ("approved", "mismatch"):
        raise HTTPException(422, "Evento inválido")


@app.get("/api/orders")
def orders() -> list[Order]:
    with closing(sqlite3.connect(db_path)) as db:
        return [
            Order.model_validate_json(row[0])
            for row in db.execute("SELECT json FROM orders ORDER BY rowid DESC")
        ]


@app.post("/api/orders", status_code=201)
def create_order(order: Order) -> Order:
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute(
            "SELECT json FROM orders WHERE id=?", (order.id,)
        ).fetchone()
        if previous:
            if Order.model_validate_json(previous[0]) != order:
                raise HTTPException(
                    409,
                    "Já existe um pedido diferente com este número. Use outro número.",
                )
        else:
            db.execute(
                "INSERT INTO orders VALUES (?,?)", (order.id, order.model_dump_json())
            )
    return order


@app.get("/api/history")
def history():
    with closing(sqlite3.connect(db_path)) as db:
        return [
            json.loads(row[0])
            for row in db.execute(
                "SELECT json FROM events ORDER BY rowid DESC LIMIT 100"
            )
        ]


@app.get("/api/rtsp")
def rtsp_frame():
    # The address is never taken from a client request.
    if not rtsp_url.startswith(("rtsp://", "rtsps://")):
        raise HTTPException(
            503, "Configure RTSP_URL no servidor para usar esta câmera."
        )
    if not frame_lock.acquire(blocking=False):
        raise HTTPException(409, "Câmera ocupada. Tente novamente.")
    try:
        capture = cv2.VideoCapture(
            rtsp_url,
            cv2.CAP_FFMPEG,
            [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
                4000,
                cv2.CAP_PROP_READ_TIMEOUT_MSEC,
                4000,
            ],
        )
        try:
            success, frame = capture.read()
            if not success:
                raise HTTPException(502, "Não foi possível ler o sinal RTSP.")
            ok, encoded = cv2.imencode(".jpg", frame)
            if not ok:
                raise HTTPException(502, "Falha ao converter o quadro.")
            return Response(
                encoded.tobytes(),
                media_type="image/jpeg",
                headers={"Cache-Control": "no-store"},
            )
        finally:
            capture.release()
    except cv2.error:
        raise HTTPException(502, "Falha ao ler a câmera RTSP.") from None
    finally:
        frame_lock.release()


def read_image(file):
    if file.size and file.size > max_bytes:
        raise HTTPException(413, "Use uma foto de até 8 MB.")
    try:
        with Image.open(
            io.BytesIO(file.file.read(max_bytes + 1)), formats=["JPEG", "PNG", "WEBP"]
        ) as source:
            if source.width * source.height > 20_000_000:
                raise HTTPException(413, "A imagem excede 20 megapixels.")
            if getattr(source, "is_animated", False):
                raise HTTPException(422, "Use uma foto estática.")
            return ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Envie uma foto válida em JPG, PNG ou WebP.") from None


def transition(session, key, required):
    """Serialize changes, emitting a webhook only for a new stable count."""
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM readings WHERE updated < unixepoch()-86400")
        prev = db.execute(
            "SELECT fingerprint, streak, last_sent FROM readings WHERE session=?",
            (session,),
        ).fetchone()
        streak = prev[1] + 1 if prev and prev[0] == key else 1
        last = prev[2] if prev else None
        stable = streak >= required
        send = stable and last != key
        db.execute(
            "INSERT OR REPLACE INTO readings VALUES (?,?,?,?,unixepoch())",
            (session, key, streak, key if send else last),
        )
        return stable, send


def deliver(payload):
    remote = bool(external_url)
    try:
        result = httpx.post(
            external_url if remote else local_url,
            json=payload,
            timeout=3,
            follow_redirects=False,
            trust_env=False,
        )
        code = result.status_code
    except (httpx.HTTPError, httpx.InvalidURL):
        code = None
    return {
        **payload,
        "target": "external" if remote else "local",
        "http": code,
        "delivered": code is not None and 200 <= code < 300,
    }


def review_reason(box):
    # These are capture heuristics. A model score is not a calibrated probability.
    if (
        box["x"] <= 0.003
        or box["y"] <= 0.003
        or box["x"] + box["w"] >= 0.997
        or box["y"] + box["h"] >= 0.997
    ):
        return "edge"
    if box["w"] * box["h"] < 0.02:
        return "small"
    if box["confidence"] < 0.65:
        return "weak"
    return None


@app.post("/api/inspect")
def inspect(
    order: Annotated[str, Form(max_length=24000)],
    session: Annotated[UUID, Form()],
    source: Annotated[Literal["upload", "webcam", "rtsp"], Form()],
    image: Annotated[UploadFile, File()],
):
    try:
        purchase = Order.model_validate_json(order)
    except ValidationError:
        raise HTTPException(
            422, "Verifique o JSON do pedido, os SKUs e as quantidades."
        ) from None
    expected = sum(item.quantity for item in purchase.items)
    boxes, elapsed = detect(read_image(image))
    counted = len(boxes)
    for box in boxes:
        box["review"] = review_reason(box)
    review_count = sum(box["review"] is not None for box in boxes)
    outcome = {
        "order_id": purchase.id,
        "supplier": purchase.supplier,
        "expected": expected,
        "counted": counted,
        "delta": counted - expected,
        "source": source,
        "status": "approved" if counted == expected else "mismatch",
        "review_count": review_count,
        "review_recommended": counted == 0 or review_count > 0,
    }
    key = json.dumps([source, purchase.model_dump(), counted])
    stable, send = transition(
        str(session), key, 3 if source in ("webcam", "rtsp") else 1
    )
    event = None
    if send:
        payload = {
            **outcome,
            "items": purchase.model_dump()["items"],
            "id": str(uuid4()),
            "time": datetime.now(UTC).isoformat(),
        }
        event = deliver(payload)
        with closing(sqlite3.connect(db_path)) as db, db:
            db.execute(
                "INSERT INTO events VALUES (?,?)", (event["id"], json.dumps(event))
            )
    return {**outcome, "boxes": boxes, "ms": elapsed, "stable": stable, "event": event}
