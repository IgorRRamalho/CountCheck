<p align="center">
  <a name="top" href="#order-4081"><img src="readme/countcheck.svg" width="100%" alt="CountCheck — a delivery goes from 10 boxes to the full order of 12"></a>
</p>

<h1 align="center">Box counting with computer vision</h1>

<p align="center">
  <strong>CountCheck</strong> is an open-source tool for checking incoming shipments against purchase orders.<br>
  Use a photo, webcam or RTSP camera to spot missing or extra boxes at the receiving dock.
</p>

<p align="center">
  <a href="#order-4081"><img src="readme/demo.svg" alt="View the demo"></a>
  <a href="#run-with-docker"><img src="readme/docker.svg" alt="Run with Docker Compose"></a>
  <a href="#api-and-webhooks"><img src="readme/api.svg" alt="Use the API and configure webhooks"></a>
  <a href="../LICENSE"><img src="readme/mit.svg" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#check-a-shipment">Check a shipment</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#contribute">Contribute</a> ·
  <a href="../AGENTS.md">AI setup guide (PT-BR)</a> ·
  <a href="../README.md"><strong>Português</strong></a>
</p>

## Order 4081

The order calls for **12 boxes**. CountCheck has marked **10** on the table. Expand the next two readings to see what happens as the rest arrive.

![The CountCheck dashboard marks ten boxes in green and reports two missing](readme/recebimento-10.jpg)

<details>
<summary><strong>＋ Add one box</strong> · See the second reading</summary>

**11 of 12.** One box is still missing. The API reports a new mismatch with `delta: -1`.

![The eleventh box fills the third position in the last row, leaving one missing](readme/recebimento-11.jpg)

</details>

<details>
<summary><strong>＋ Add the last box</strong> · See the result and webhook</summary>

**12 of 12.** The count matches the order. The dashboard shows **Recebimento aprovado** and the local webhook receiver returns HTTP 204.

![All twelve boxes marked, the order count approved and webhook delivery confirmed](readme/recebimento-12.jpg)

This excerpt shows the approval event sent by the API.

```json
{
  "order_id": "4081",
  "supplier": "Distribuidora Horizonte",
  "expected": 12,
  "counted": 12,
  "delta": 0,
  "source": "upload",
  "status": "approved"
}
```

</details>

## Run with Docker

Install Docker with Compose and clone or download this repository. The included [ONNX model](../api/models/cartons.onnx) runs on the CPU. Start both services from the directory containing [docker-compose.yml](../docker-compose.yml).

```sh
docker compose up -d --build
```

Leave `WEBHOOK_URL` empty to use the local receiver. If an external destination is already configured, it will receive the test events. The interface is in Brazilian Portuguese.

1. Open [localhost:3081](http://localhost:3081) and wait for **API online**.
2. Choose **JSON → Importar arquivo**, open [docs/readme/4081.json](readme/4081.json) and click **Salvar e selecionar**.
3. Click **Enviar foto** and choose [docs/readme/10-caixas.png](readme/10-caixas.png). This image from the [API tests](../api/tests/test_countcheck.py) uses simple shapes. Expect 10 detections and **Faltam 2 caixas** (2 boxes short).
4. Open **Histórico** and select an entry to see the event JSON and webhook response.

> [!TIP]
> **Want to test an overage?** Create an order with a different ID for 9 boxes. Send the same test image to see **Sobra 1 caixa** (1 extra box).

Use `docker compose down` to stop the services and `docker compose up -d` to start them again. The Compose volume `receiving` keeps orders and event history.

## Check a shipment

Click **Selecionar pedido**. Use **Novo pedido** to enter the order number, supplier, SKU and box count. Choose **Adicionar item** for each additional SKU. Find an existing order under **Salvos** by searching for its number or supplier.

| Input | How to use it |
| --- | --- |
| Photo | Click **Enviar foto**. The browser resizes large JPEGs up to 32 MiB. Use still PNG or WebP files up to 8 MiB and 20 megapixels. |
| Webcam | Select **Usar câmera → Webcam deste dispositivo** and allow access. |
| IP camera | Set `RTSP_URL` and select **Usar câmera → Câmera RTSP**. |

Choose **Recortar foto** to isolate a shipment before analysis. Drag around the entire batch and click **Contar nesta área**. The browser sends only the selected region.

A photo triggers an event on the first reading. For camera input, CountCheck waits for **three consecutive matching counts** before sending a result.

> [!IMPORTANT]
> Approval covers the **total box count**. The detector cannot read labels or identify individual SKUs or contents. Take an overhead shot and leave space between boxes. Check dashed yellow outlines and look for missed boxes. The count matched the reference on [44 of 121 real photos](avaliacao.md). Keep a human check before updating inventory.

<details>
<summary><strong>Inspect a purchase order with two SKUs</strong></summary>

Each unit of `quantity` represents a box. The [sample order](readme/4081.json) expects 8 medium and 4 large boxes. A shipment with 6 of each would also pass the count, even though the mix is wrong.

```json
{
  "id": "4081",
  "supplier": "Distribuidora Horizonte",
  "items": [
    { "sku": "CX-KRAFT-M", "quantity": 8 },
    { "sku": "CX-KRAFT-G", "quantity": 4 }
  ]
}
```

Use 1–32 ASCII letters, digits, hyphens or underscores for `id`. Each order accepts 1–100 items with integer quantities from 1 to 9999. Both `supplier` and `sku` accept 1–80 characters.

</details>

<details>
<summary><strong>Configure RTSP, webhooks, port and confidence</strong></summary>

Create a root `.env` file using [.env.example](../.env.example) or edit the existing one. Run `docker compose up -d` to apply changes.

| Variable | Purpose |
| --- | --- |
| `PORT` | Local port for the dashboard and API. Defaults to `3081`. |
| `RTSP_URL` | Optional URL of an authorized camera reachable from the API container. |
| `WEBHOOK_URL` | Optional HTTP endpoint for photo and camera events. |
| `CONFIDENCE` | Minimum detection score. Set a value greater than 0 and less than 1. Defaults to `0.55`. |

Keep credentials in `.env`. Compose binds the web service to `127.0.0.1`. The API does not require authentication.

</details>

## API and webhooks

With both services running, open a terminal at the repository root. This example uses `curl` and `uuidgen` to send the test image and [order 4081](readme/4081.json) as `multipart/form-data`.

```sh
curl -fsS http://localhost:3081/api/inspect \
  -F 'order=<docs/readme/4081.json' \
  -F "session=$(uuidgen)" \
  -F 'source=upload' \
  -F 'image=@docs/readme/10-caixas.png'
```

The test image produces the first result below. Replace the path after `image=@` to test your own photo. The `delta` field is the detected count minus the 12 boxes ordered.

| Count | `delta` | `status` |
| ---: | ---: | --- |
| 10 | −2 | `mismatch` |
| 12 | 0 | `approved` |
| 13 | +1 | `mismatch` |

<details>
<summary><strong>Save an order and interpret API responses</strong></summary>

The inspection request reads its own order JSON. To save the order for later use in the dashboard, send it to the orders endpoint.

```sh
curl -fsS http://localhost:3081/api/orders \
  -H 'Content-Type: application/json' \
  --data-binary @docs/readme/4081.json
```

An existing ID with different order data returns HTTP 409. Choose a new ID for a different order.

| Endpoint | Result |
| --- | --- |
| `GET /api/health` | Detector, confidence threshold, webhook target and whether RTSP is configured |
| `GET /api/orders` | Saved purchase orders |
| `POST /api/orders` | Saves a purchase order |
| `POST /api/inspect` | Count, difference, bounding boxes, inference time and an optional event |
| `GET /api/history` | Up to 100 events, newest first |
| `GET /api/rtsp` | A single JPEG frame from the configured camera |

- `boxes` lists each detection's confidence and `x`, `y`, `w`, `h` as fractions of the image dimensions. Each box includes a `review` reason of `edge`, `small`, `weak` or `null`.
- Both the response and the webhook include `review_recommended` and `review_count`. An `approved` result only indicates a matching total. Direct API uploads are limited to 8 MiB and 20 megapixels.
- Reuse the same `session` UUID for consecutive camera frames. With `source=webcam` or `source=rtsp`, three consecutive readings with the same source, order and count produce `stable: true`.
- `event` is `null` while the reading is unstable or repeats the last result sent in the session.

</details>

<details>
<summary><strong>Send events to another system</strong></summary>

Set `WEBHOOK_URL` in `.env` and run `docker compose up -d`. The API sends an HTTP POST with the order ID, supplier, items, count, expected quantity, difference, source, status, event ID and UTC timestamp. The photo stays out of the payload. By default, the API uses its local receiver.

Open **Histórico** to inspect `target`, `http` and `delivered`. These are local delivery details. The outgoing event omits them. Failed deliveries are recorded without automatic retries.

</details>

## How it works

The [Next.js interface](../web/app/page.tsx) sends the image and order to the [FastAPI backend](../api/main.py). The [detector](../api/detector.py) uses ONNX Runtime on the CPU. SQLite stores orders, events and session state.

```mermaid
flowchart TD
    B("Detected boxes")
    D("Ordered boxes")
    B --> E{"Same count?"}
    D --> E
    E -->|Yes| F["approved"]
    E -->|No| G["mismatch"]
    F -->|New stable result| I("Webhook and history")
    G -->|New stable result| I
    classDef input fill:#112756,stroke:#6595ff,color:#ffffff
    class B,D,I input
    style E fill:#e9f0ff,stroke:#5379d4,color:#102248
    style F fill:#dcfce7,stroke:#16a34a,color:#14532d
    style G fill:#ffe4e6,stroke:#e11d48,color:#881337
```

The [PyTorch training script](../api/training/field.py) combines annotated photos with synthetic scenes. The ImageGen scenes shown in the screenshots were excluded from training. Read the [benchmark and dataset credits](avaliacao.md) and [test your own photos offline](operacao.md#medir-com-fotos-da-sua-doca) before relying on the counts.

The [operations guide in Portuguese](operacao.md) covers camera placement, confidence settings, backups and troubleshooting.

## Contribute

Did the detector miss a box or count it twice? Open an issue with the expected and observed counts, image source and `CONFIDENCE` value. Only share authorized photos with personal data and shipping labels obscured.

For changes to the detector, compare the same photo and order before and after your change and include the results in the pull request.

<details>
<summary><strong>Test the API and ONNX detector</strong></summary>

From the repository root, use a Python 3.11 virtual environment to match the [API container](../api/Dockerfile). The [tests](../api/tests/test_countcheck.py) use a temporary database and a local HTTP receiver.

```sh
python -m pip install -r api/tests/requirements.txt
python -m pytest -q api/tests
```

</details>

<details>
<summary><strong>Run the TypeScript check</strong></summary>

With Node.js and npm installed, start at the repository root. The [Docker build](../web/Dockerfile) uses Node.js 24.

```sh
cd web
npm ci
npm run check
```

</details>

<p align="center">
  <a href="../LICENSE">MIT license</a> · <a href="../README.md">Português</a> · <a href="#top">Back to top ↑</a>
</p>
