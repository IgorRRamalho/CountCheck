import { ReactNode, useEffect, useRef, useState } from "react";
import { ArrowUpFromLine, ChevronRight, Plus, Video, Radio, X } from "lucide-react";
import { Delivery, difference, Health, Order, parseOrder, request, sources } from "./inspection";

export function Dialog({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      onCancel={close}
      onClick={(e) => {
        if (e.target === dialog.current) close();
      }}
    >
      <div className="dialog-body">
        <div className="row mb-5">
          <h2>{title}</h2>
          <button className="icon" onClick={close} aria-label="Fechar">
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}

export function History({ view }: { view: (event: Delivery) => void }) {
  const [events, setEvents] = useState<Delivery[]>();
  const [error, setError] = useState(false);
  useEffect(() => {
    request("/api/history")
      .then((r) => r.json())
      .then(setEvents)
      .catch(() => setError(true));
  }, []);
  if (error) return <p role="alert">Não foi possível consultar o histórico.</p>;
  if (!events) return <p>Buscando conferências…</p>;
  if (!events.length) return <p>Nenhuma conferência registrada.</p>;
  return (
    <div className="history">
      {events.map((e) => (
        <button key={e.id} className="row choice" onClick={() => view(e)}>
          <div>
            <strong>
              #{e.order_id} · {e.counted}/{e.expected}
            </strong>
            <p>
              {new Date(e.time).toLocaleString("pt-BR")} · {sources[e.source]}
            </p>
          </div>
          <span className={e.delta ? "negative" : "positive"}>
            {!e.delta && e.review_recommended ? "Total igual · revisar" : difference(e.delta)}
          </span>
          <ChevronRight />
        </button>
      ))}
    </div>
  );
}

export function CameraOptions({
  health,
  start,
}: {
  health: Health | null;
  start: (type: "webcam" | "rtsp") => void;
}) {
  return (
    <>
      <p>
        Posicione a câmera acima da bancada, com as caixas separadas e visíveis. O alerta sai após
        três leituras iguais.
      </p>
      <button className="choice mt-5" onClick={() => start("webcam")}>
        <Video /> Webcam deste dispositivo <ChevronRight />
      </button>
      <button className="choice" disabled={!health?.rtsp} onClick={() => start("rtsp")}>
        <Radio /> Câmera RTSP <ChevronRight />
      </button>
      {!health?.rtsp && (
        <p className="mt-4">Para habilitar RTSP, configure RTSP_URL no servidor.</p>
      )}
    </>
  );
}

const emptyOrder: Order = { id: "", supplier: "", items: [{ sku: "", quantity: 1 }] };
type Tab = "Salvos" | "Novo pedido" | "JSON";

export function OrderEditor({
  order,
  save,
  importJson,
}: {
  order?: Order;
  save: (order: Order) => void;
  importJson: boolean;
}) {
  const [tab, change] = useState<Tab>(importJson ? "JSON" : "Salvos");
  const [all, setAll] = useState<Order[]>();
  const [search, setSearch] = useState("");
  const [text, setText] = useState(JSON.stringify(order ?? emptyOrder, null, 2));
  const [form, setForm] = useState(emptyOrder);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    request("/api/orders")
      .then((r) => r.json())
      .then((orders: Order[]) => {
        setAll(orders);
        if (!orders.length) change((prev) => (prev === "Salvos" ? "Novo pedido" : prev));
      })
      .catch(() => setError("Sem conexão com o banco de pedidos. Confira se a API está ativa."));
  }, []);
  async function submit() {
    let value: Order;
    try {
      value = parseOrder(tab === "JSON" ? text : JSON.stringify(form));
    } catch {
      setError(
        "Confira o número do pedido, fornecedor, SKU e quantidades inteiras positivas. No JSON, use apenas os campos indicados.",
      );
      return;
    }
    setBusy(true);
    try {
      const response = await request("/api/orders", {
        method: "POST",
        body: JSON.stringify(value),
        headers: { "Content-Type": "application/json" },
      });
      save(await response.json());
    } catch (e) {
      setError(
        e instanceof Error && !(e instanceof TypeError)
          ? e.message
          : "Falha ao salvar. Verifique a conexão com o servidor.",
      );
    } finally {
      setBusy(false);
    }
  }
  const filtered = all?.filter((o) =>
    (o.id + " " + o.supplier).toLowerCase().includes(search.trim().toLowerCase()),
  );
  return (
    <>
      <div className="tabs mb-4">
        {(["Salvos", "Novo pedido", "JSON"] as Tab[]).map((name) => (
          <button
            disabled={busy}
            key={name}
            aria-pressed={tab === name}
            onClick={() => {
              setError("");
              change(name);
            }}
          >
            {name}
          </button>
        ))}
      </div>
      {tab === "Salvos" ? (
        <>
          <input
            aria-label="Buscar pedidos"
            placeholder="Buscar número ou fornecedor"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <div className="history mt-3">
            {filtered?.map((item) => (
              <button key={item.id} className="choice" onClick={() => save(item)}>
                <span className="truncate">
                  <strong>
                    #{item.id} · {item.supplier}
                  </strong>
                  <span className="block">
                    {item.items.reduce((n, i) => n + i.quantity, 0)} un.
                  </span>
                </span>
                <ChevronRight />
              </button>
            ))}
            {filtered?.length === 0 && (
              <p>Nenhum pedido encontrado. Cadastre um novo ou importe o JSON.</p>
            )}
          </div>
        </>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
        >
          {tab === "JSON" ? (
            <>
              <div className="row mt-4 mb-2">
                <label htmlFor="json">Pedido em JSON</label>
                <label className="link cursor-pointer flex gap-2 items-center">
                  <ArrowUpFromLine /> Importar arquivo
                  <input
                    className="sr-only"
                    type="file"
                    accept=".json,application/json"
                    onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      if (file.size > 96000) return setError("O arquivo excede 96 KB.");
                      try {
                        setText(await file.text());
                        setError("");
                      } catch {
                        setError("Falha ao ler arquivo.");
                      }
                    }}
                  />
                </label>
              </div>
              <textarea
                id="json"
                spellCheck={false}
                value={text}
                onChange={(e) => {
                  setText(e.target.value);
                  setError("");
                }}
              />
            </>
          ) : (
            <div className="fields">
              <label>
                Número do pedido
                <input
                  required
                  pattern="[A-Za-z0-9_\-]+"
                  title="Letras, números, hífen ou sublinhado"
                  maxLength={32}
                  value={form.id}
                  onChange={(e) => setForm({ ...form, id: e.target.value })}
                />
              </label>
              <label>
                Fornecedor
                <input
                  required
                  maxLength={80}
                  value={form.supplier}
                  onChange={(e) => setForm({ ...form, supplier: e.target.value })}
                />
              </label>
              {form.items.map((item, index) => (
                <div key={index} className="flex items-end gap-3">
                  <label className="flex-1">
                    SKU
                    <input
                      required
                      maxLength={80}
                      value={item.sku}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          items: form.items.map((it, i) =>
                            i === index ? { ...it, sku: e.target.value } : it,
                          ),
                        })
                      }
                    />
                  </label>
                  <label className="w-28">
                    Caixas
                    <input
                      required
                      type="number"
                      min={1}
                      max={9999}
                      value={item.quantity || ""}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          items: form.items.map((it, i) =>
                            i === index ? { ...it, quantity: Number(e.target.value) } : it,
                          ),
                        })
                      }
                    />
                  </label>
                  {form.items.length > 1 && (
                    <button
                      type="button"
                      className="icon mb-1"
                      aria-label="Remover item"
                      onClick={() =>
                        setForm({ ...form, items: form.items.filter((_, i) => i !== index) })
                      }
                    >
                      <X />
                    </button>
                  )}
                </div>
              ))}
              <button
                type="button"
                className="link"
                disabled={form.items.length >= 100}
                onClick={() =>
                  setForm({ ...form, items: [...form.items, { sku: "", quantity: 1 }] })
                }
              >
                <Plus />
                Adicionar item
              </button>
            </div>
          )}
          <p className="text-sm my-4">A câmera confere o total de caixas, sem diferenciar SKUs.</p>
          <button disabled={busy} className="btn primary w-full">
            {busy ? "Salvando…" : "Salvar e selecionar"}
          </button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </>
  );
}
