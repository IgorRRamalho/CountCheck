import { PointerEvent, useEffect, useRef, useState } from "react";

const full = { x: 0, y: 0, w: 1, h: 1 };
type Region = typeof full;
const unit = (n: number) => Math.min(1, Math.max(0, n));

async function renderPhoto(image: HTMLImageElement, region: Region): Promise<File> {
  const width = image.naturalWidth * region.w;
  const height = image.naturalHeight * region.h;
  const scale = Math.min(1, 2560 / Math.max(width, height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d");
  if (!ctx || !canvas.width || !canvas.height) throw new Error("Escolha uma área maior.");
  ctx.drawImage(
    image,
    image.naturalWidth * region.x,
    image.naturalHeight * region.y,
    width,
    height,
    0,
    0,
    canvas.width,
    canvas.height,
  );
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (blob) => {
        if (!blob || blob.size > 8388608) reject(new Error("Selecione uma área menor."));
        else resolve(new File([blob], "bancada.jpg", { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.94,
    ),
  );
}

// A JPEG may be less than 8 MiB yet exceed the server's pixel limit.
// Leave standard files untouched, including non-JPEGs for API validation.
export async function preparePhoto(file: File) {
  if (file.size > 32 * 1024 * 1024) throw new Error("A foto excede 32 MB.");
  const signature = new Uint8Array(await file.slice(0, 3).arrayBuffer());
  if (signature[0] !== 255 || signature[1] !== 216 || signature[2] !== 255) return file;
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    if (file.size <= 8388608 && img.naturalWidth * img.naturalHeight <= 20000000) return file;
    return await renderPhoto(img, full);
  } catch {
    throw new Error("Não foi possível abrir a foto. Use outro JPG ou reduza a resolução.");
  } finally {
    URL.revokeObjectURL(url);
  }
}

export function PhotoCrop({ file, submit }: { file: File; submit: (photo: File) => void }) {
  const ref = useRef<HTMLImageElement>(null);
  const start = useRef<{ x: number; y: number } | null>(null);
  const [region, select] = useState(full);
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!ref.current) return;
    if (
      file.size > 32 * 1024 * 1024 ||
      !["image/jpeg", "image/png", "image/webp"].includes(file.type)
    ) {
      setError("Escolha uma foto JPG, PNG ou WebP de até 32 MB.");
      return;
    }
    const url = URL.createObjectURL(file);
    ref.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file]);
  function point(e: PointerEvent<HTMLDivElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    return {
      x: unit((e.clientX - rect.left) / rect.width),
      y: unit((e.clientY - rect.top) / rect.height),
    };
  }
  function drag(e: PointerEvent<HTMLDivElement>) {
    if (!e.isPrimary || !start.current) return;
    const a = start.current,
      b = point(e);
    select({
      x: Math.min(a.x, b.x),
      y: Math.min(a.y, b.y),
      w: Math.abs(b.x - a.x),
      h: Math.abs(b.y - a.y),
    });
  }
  async function confirm() {
    const img = ref.current;
    if (!img || !ready || busy) return;
    setBusy(true);
    try {
      const result = await renderPhoto(img, region);
      if (img.isConnected) submit(result);
    } catch {
      setError("Não foi possível recortar a foto. Selecione uma área maior ou tente outra imagem.");
      setBusy(false);
    }
  }
  return (
    <div className="crop">
      <p>
        Arraste sobre o lote que deseja contar. Inclua as caixas inteiras e deixe outros pedidos
        fora do quadro.
      </p>
      <div
        className="crop-area"
        onPointerDown={(e) => {
          if (!e.isPrimary || e.button !== 0 || !ready) return;
          e.currentTarget.setPointerCapture(e.pointerId);
          start.current = point(e);
        }}
        onPointerMove={drag}
        onPointerUp={(e) => {
          drag(e);
          if (e.isPrimary) start.current = null;
        }}
        onLostPointerCapture={() => {
          start.current = null;
        }}
      >
        <img
          ref={ref}
          alt="Selecione o lote"
          draggable={false}
          onLoad={() => setReady(true)}
          onError={() => setError("Não foi possível abrir essa foto.")}
        />
        {ready && (
          <div
            style={{
              left: region.x * 100 + "%",
              top: region.y * 100 + "%",
              width: region.w * 100 + "%",
              height: region.h * 100 + "%",
            }}
          />
        )}
      </div>
      <details>
        <summary>Ajustar margens em porcentagem</summary>
        <div className="grid grid-cols-2 gap-3 my-3">
          {(["Esquerda", "Direita", "Topo", "Base"] as const).map((label, i) => {
            const margins = [
              region.x,
              1 - region.x - region.w,
              region.y,
              1 - region.y - region.h,
            ].map((v) => Math.round(v * 100));
            return (
              <label key={label}>
                {label} · {margins[i]}%
                <input
                  className="block w-full"
                  type="range"
                  min={0}
                  max={Math.max(0, 98 - margins[i ^ 1])}
                  value={margins[i]}
                  onChange={(e) => {
                    margins[i] = Number(e.target.value);
                    const [l, r, t, b] = margins.map((v) => v / 100);
                    select({ x: l, y: t, w: 1 - l - r, h: 1 - t - b });
                  }}
                />
              </label>
            );
          })}
        </div>
      </details>
      {error && <p role="alert">{error}</p>}
      <div className="row mt-5">
        <button className="link" onClick={() => select(full)}>
          Foto inteira
        </button>
        <button
          className="btn primary"
          disabled={!ready || busy || region.w < 0.02 || region.h < 0.02}
          onClick={confirm}
        >
          Contar nesta área
        </button>
      </div>
    </div>
  );
}
