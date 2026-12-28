export type Order = { id: string; supplier: string; items: { sku: string; quantity: number }[] };
export const sources = { upload: "Imagem", webcam: "Webcam", rtsp: "RTSP" };
export type Source = keyof typeof sources;
export type Health = {
  detector: string;
  threshold: number;
  rtsp: boolean;
  webhook: "external" | "local";
};
type Reading = {
  order_id: string;
  supplier: string;
  expected: number;
  counted: number;
  delta: number;
  status: "approved" | "mismatch";
  review_recommended?: boolean;
  review_count?: number;
  source: Source;
};
export type Delivery = Reading & {
  id: string;
  time: string;
  target: string;
  delivered: boolean;
  http: number | null;
};
export const reviewReasons = {
  edge: "Na borda do quadro",
  small: "Caixa pequena na imagem",
  weak: "Pontuação baixa",
};
export type Result = Reading & {
  boxes: {
    x: number;
    y: number;
    w: number;
    h: number;
    confidence: number;
    review: keyof typeof reviewReasons | null;
  }[];
  ms: number;
  stable: boolean;
  event: Delivery | null;
};

export function parseOrder(text: string): Order {
  const order = JSON.parse(text);
  if (
    !order ||
    typeof order.id !== "string" ||
    !/^[A-Za-z0-9_-]{1,32}$/.test(order.id) ||
    typeof order.supplier !== "string" ||
    !order.supplier.trim() ||
    order.supplier.length > 80 ||
    !Array.isArray(order.items) ||
    !order.items.length ||
    order.items.length > 100 ||
    Object.keys(order).length !== 3 ||
    text.length > 24000 ||
    !order.items.every(
      (item: Order["items"][number]) =>
        item &&
        typeof item.sku === "string" &&
        item.sku.trim() &&
        item.sku.length <= 80 &&
        Number.isInteger(item.quantity) &&
        item.quantity > 0 &&
        item.quantity <= 9999 &&
        Object.keys(item).length === 2,
    )
  )
    throw new Error();
  return order;
}

export function difference(n: number) {
  if (!n) return "Recebimento aprovado";
  const count = Math.abs(n);
  return (
    (n < 0 ? (count === 1 ? "Falta " : "Faltam ") : count === 1 ? "Sobra " : "Sobram ") +
    count +
    (count === 1 ? " caixa" : " caixas")
  );
}

export async function request(path: string, init?: RequestInit) {
  const response = await fetch(path, { cache: "no-store", ...init });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(
      typeof data.detail === "string" ? data.detail : "Falha na comunicação com a API.",
    );
  }
  return response;
}

export async function capture(video: HTMLVideoElement) {
  if (!video.videoWidth || video.srcObject === null)
    throw new Error("Sinal da câmera interrompido.");
  const canvas = document.createElement("canvas");
  const scale = Math.min(1, 1440 / video.videoWidth);
  canvas.width = video.videoWidth * scale;
  canvas.height = video.videoHeight * scale;
  canvas.getContext("2d")!.drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise<Blob>((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("Falha na captura."))),
      "image/jpeg",
      0.91,
    ),
  );
}
