"use client";

import { useRef, useState } from "react";
import {
  Box,
  Camera,
  Check,
  ChevronDown,
  ChevronRight,
  CircleCheck,
  CircleHelp,
  CircleStop,
  Crop,
  ClipboardList,
  Clock3,
  CodeXml,
  FileJson,
  History as HistoryIcon,
  ImageUp,
  LoaderCircle,
  Maximize,
  Minimize,
  PackageCheck,
  Plus,
  Radio,
  Scan,
  ScanLine,
  TriangleAlert,
  Video,
  Webhook,
  Zap,
} from "lucide-react";
import { CameraOptions, Dialog, History, OrderEditor } from "./dialogs";
import { Delivery, difference, Order, reviewReasons, sources } from "./inspection";
import { PhotoCrop } from "./photo";
import { useInspection } from "./use-inspection";

type Panel =
  | "Pedido de compra"
  | "Histórico"
  | "Integrações"
  | "Usar câmera"
  | "Detalhes do webhook"
  | "Como conferir"
  | "Recortar foto"
  | null;
export default function Dashboard() {
  const scan = useInspection();
  const { order, source, busy, live, frame, stopped, error, health, events } = scan;
  const [panel, show] = useState<Panel>(null);
  const [detail, select] = useState<Delivery>();
  const [visible, annotate] = useState(true);
  const [json, setJson] = useState(false);
  const [full, expand] = useState(false);
  const pending = useRef<File | "camera" | undefined>(undefined);
  const cropNext = useRef(false);
  const [cropFile, setCropFile] = useState<File>();
  const upload = useRef<HTMLInputElement>(null);
  const result = frame?.result;
  const expected = order?.items.reduce((total, item) => total + item.quantity, 0) ?? 0;
  const approved = result?.status === "approved";
  const review = result?.review_recommended;
  const stable = !!result?.stable;
  const label = stable
    ? approved
      ? review
        ? "Revisar"
        : "Conferido"
      : "Divergência"
    : result
      ? "Confirmando"
      : "Aguardando";
  const color = !stable ? "" : approved ? "positive" : "negative";
  function orders(importFile = false, next?: File | "camera") {
    pending.current = next;
    setJson(importFile);
    show("Pedido de compra");
  }
  const receive = (event: Delivery) => {
    select(event);
    show("Detalhes do webhook");
  };
  function prepare(file: File, purchase: Order) {
    if (cropNext.current) {
      scan.reset({ order: purchase });
      setCropFile(file);
      show("Recortar foto");
    } else {
      scan.reset({ order: purchase, source: "upload", file });
      show(null);
    }
  }
  function chooseImage() {
    cropNext.current = false;
    upload.current?.click();
  }
  function selectOrder(value: Order) {
    const next = pending.current;
    pending.current = undefined;
    if (next instanceof File) return prepare(next, value);
    scan.reset({ order: value });
    show(next === "camera" ? "Usar câmera" : null);
  }
  function chooseCamera() {
    if (order) show("Usar câmera");
    else orders(false, "camera");
  }

  return (
    <>
      <header>
        <div className="wrap bar flex items-center">
          <div className="brand">
            <img src="/icon.svg" alt="" width="36" height="36" />
            CountCheck
          </div>
          <nav className="flex">
            <button
              className="active"
              aria-current="page"
              onClick={() => window.scrollTo({ top: 0 })}
            >
              <ScanLine />
              Conferência
            </button>
            <button onClick={() => show("Histórico")}>
              <HistoryIcon />
              Histórico
            </button>
            <button onClick={() => show("Integrações")}>
              <Webhook />
              Integrações
            </button>
          </nav>
          <div className="flex items-center ml-auto gap-5">
            <span className="connection">
              <i className={health ? "online" : ""} />
              {health ? "API online" : "Sem conexão"}
            </span>
            <span className="divider" />
            <button
              className="icon"
              aria-label="Como conferir"
              onClick={() => show("Como conferir")}
            >
              <CircleHelp size={20} />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        <div className="intro row">
          <div>
            <h1>Conferência de recebimento</h1>
            <p>Compare as caixas detectadas com o pedido de compra.</p>
          </div>
          <div className="actions flex gap-3">
            <input
              hidden
              ref={upload}
              type="file"
              aria-label="Imagem para análise"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file && order) prepare(file, order);
                else if (file) orders(false, file);
                e.target.value = "";
              }}
            />
            <button className="btn" onClick={chooseImage}>
              <ImageUp />
              Enviar foto
            </button>
            <button className="btn primary" onClick={chooseCamera}>
              <Camera />
              Usar câmera
            </button>
          </div>
        </div>
        <div className="workspace grid">
          <section
            className={"card viewer " + (full ? "expanded" : "")}
            onKeyDown={(e) => {
              if (e.key === "Escape") expand(false);
            }}
          >
            <div className="row viewhead">
              <h2>
                <ScanLine />
                Visão da bancada
              </h2>
              {!source ? (
                <button
                  className="link"
                  onClick={() => {
                    cropNext.current = true;
                    upload.current?.click();
                  }}
                >
                  <Crop />
                  Recortar foto
                </button>
              ) : (
                <div className="tools flex items-center">
                  <button
                    disabled={!frame}
                    className="toggle"
                    role="switch"
                    aria-checked={!!frame && visible}
                    onClick={() => annotate(!visible)}
                  >
                    Marcações <i />
                  </button>
                  <span className="divider" />
                  <button
                    className="icon"
                    disabled={!frame && !full}
                    aria-label={full ? "Reduzir" : "Expandir imagem"}
                    onClick={() => expand(!full)}
                  >
                    {full ? <Minimize /> : <Maximize />}
                  </button>
                </div>
              )}
            </div>
            <div className={"screen " + (!source ? "empty" : "")}>
              {!source && (
                <div className="start">
                  <div className="emblem">
                    <Box />
                    <Scan />
                  </div>
                  <h2>{order ? "Tudo pronto para a leitura" : "Comece pelo pedido de compra"}</h2>
                  <p>
                    {order
                      ? "Envie uma foto ou use a câmera com as caixas separadas e vistas de cima."
                      : "Selecione um pedido salvo, cadastre os itens ou importe um arquivo JSON."}
                  </p>
                  {order ? (
                    <button className="btn primary" onClick={chooseImage}>
                      <ImageUp />
                      Escolher foto
                    </button>
                  ) : (
                    <button className="btn primary" onClick={() => orders()}>
                      <Plus />
                      Selecionar pedido
                    </button>
                  )}
                </div>
              )}
              {frame && (
                <div className={result && result.counted > 20 ? "picture dense" : "picture"}>
                  <img
                    className="photo"
                    src={frame.url}
                    alt={"Bancada com " + result?.counted + " caixas detectadas"}
                  />
                  {visible &&
                    result?.boxes.map((box, index) => (
                      <div
                        key={index}
                        className={box.review ? "outline-box flagged" : "outline-box"}
                        title={
                          "Caixa " +
                          (index + 1) +
                          " · " +
                          Math.round(box.confidence * 100) +
                          "%" +
                          (box.review ? " · " + reviewReasons[box.review] : "")
                        }
                        style={{
                          left: box.x * 100 + "%",
                          top: box.y * 100 + "%",
                          width: box.w * 100 + "%",
                          height: box.h * 100 + "%",
                        }}
                      >
                        <b>{String(index + 1).padStart(2, "0")}</b>
                      </div>
                    ))}
                </div>
              )}
              {busy && (
                <div className="loading">
                  <LoaderCircle className="animate-spin" /> Processando imagem…
                </div>
              )}
              {error && (
                <div className="loading" role="alert">
                  <TriangleAlert />
                  {error}
                  <button className="btn" onClick={scan.retry}>
                    Tentar novamente
                  </button>
                </div>
              )}
            </div>
            <div className="row viewfoot">
              <div className="mode">
                <i className={live && !stopped && !error ? "online" : ""} />
                {stopped ? "Câmera pausada" : source ? sources[source] : "Aguardando imagem"}
              </div>
              {!source ? (
                <span className="hint">JPG até 32 MB · PNG e WebP até 8 MB</span>
              ) : (
                <div className="flex items-center gap-2">
                  <button
                    className="btn small"
                    onClick={() => {
                      scan.reset({ order: undefined });
                      expand(false);
                    }}
                  >
                    Encerrar
                  </button>
                  {live && (
                    <button
                      className="btn small"
                      onClick={() => (stopped ? scan.retry() : scan.setStopped(true))}
                    >
                      {stopped ? <Video /> : <CircleStop />}
                      {stopped ? "Retomar" : "Parar câmera"}
                    </button>
                  )}
                </div>
              )}
            </div>
          </section>

          <aside className="flex flex-col">
            <section className="card summary">
              <div className="row mb-4">
                <h2>
                  <ClipboardList />
                  Pedido de compra
                </h2>
                <button className="link" onClick={() => orders(true)}>
                  <FileJson />
                  JSON
                </button>
              </div>
              <button className="order" onClick={() => orders()}>
                <span className="truncate">
                  {order ? (
                    <>
                      <strong>#{order.id}</strong>
                      <span className="dot">·</span>
                      {order.supplier}
                    </>
                  ) : (
                    "Selecionar pedido"
                  )}
                </span>
                <ChevronDown />
              </button>
              <div className="line" />
              <div className="row">
                <h3>Contagem de caixas</h3>
                <span className={"badge " + color}>
                  {stable ? approved && !review ? <CircleCheck /> : <TriangleAlert /> : <Clock3 />}
                  {label}
                </span>
              </div>
              <div className="count" aria-live="polite">
                <b>{result?.counted ?? "–"}</b>
                <span>/</span>
                {expected || "–"}
              </div>
              <div className={"meter " + (approved && stable ? "ok" : "")} aria-hidden>
                {Array.from({ length: Math.min(24, expected || 12) }, (_, i) => {
                  const pct = Math.min(
                    1,
                    Math.max(
                      0,
                      ((result?.counted ?? 0) / (expected || 1)) * Math.min(24, expected) - i,
                    ),
                  );
                  return (
                    <div key={i}>
                      <i style={{ width: pct * 100 + "%" }} />
                    </div>
                  );
                })}
              </div>
              <div className="row legend">
                <span>
                  Contado <b>{result?.counted ?? "–"}</b>
                </span>
                <span>
                  Esperado <b>{expected || "–"}</b>
                </span>
              </div>
              <div className={"notice " + color} role="status">
                {stable && result ? (
                  <>
                    {approved ? <PackageCheck /> : <TriangleAlert />}
                    {approved && review ? "Total igual ao pedido" : difference(result.delta)}
                  </>
                ) : (
                  <>
                    <Scan />
                    {error
                      ? "Leitura indisponível"
                      : stopped
                        ? "Análise pausada"
                        : !order
                          ? "Selecione um pedido"
                          : !source
                            ? "Aguardando imagem"
                            : "Aguardando leitura estável"}
                  </>
                )}
              </div>
              {result && review && (
                <div className="review-tip">
                  <TriangleAlert aria-hidden />
                  <p>
                    {!result.counted
                      ? "Nenhuma caixa detectada. Confira a luz e o enquadramento."
                      : !visible
                        ? "Ative as marcações para revisar a contagem."
                        : result.review_count === 1
                          ? "Revise a caixa em amarelo antes de aceitar a contagem."
                          : "Revise as " +
                            result.review_count +
                            " caixas em amarelo. Se necessário, fotografe em lotes menores."}
                  </p>
                </div>
              )}
            </section>
            <section className="card logs">
              <div className="row mb-3">
                <h2>
                  <Webhook />
                  Webhooks
                </h2>
                <button className="link" onClick={() => show("Histórico")}>
                  Ver histórico
                  <ChevronRight />
                </button>
              </div>
              {events.length === 0 && <p>Aguardando a primeira leitura estável.</p>}
              {events.slice(0, 2).map((event) => (
                <button className="event" key={event.id} onClick={() => receive(event)}>
                  <span className={"delivery " + (event.delivered ? "positive" : "negative")}>
                    {event.delivered ? <Check /> : <TriangleAlert />}
                  </span>
                  <span className="text-left">
                    <strong>
                      {event.delta
                        ? "Alerta de divergência"
                        : event.review_recommended
                          ? "Total igual · revisar"
                          : "Pedido conferido"}
                    </strong>
                    <small>
                      {event.delivered ? "Enviado" : "Falha"} ·{" "}
                      {event.target === "local" ? "Local" : "Externo"} ·{" "}
                      {new Date(event.time).toLocaleTimeString("pt-BR")}
                    </small>
                  </span>
                  <span className={"http " + (event.delivered ? "positive" : "negative")}>
                    {event.http ? "HTTP " + event.http : "Erro"}
                  </span>
                </button>
              ))}
            </section>
          </aside>
        </div>
        <footer className="row">
          <span className="flex items-center gap-2">
            <Box />
            CountCheck ONNX <span className="dot">·</span> Processamento local
          </span>
          {result && (
            <span className="flex items-center gap-2">
              <Zap />
              Inferência em {result.ms.toLocaleString("pt-BR")} ms
            </span>
          )}
        </footer>
      </main>
      {panel && (
        <Dialog
          key={panel}
          title={panel}
          close={() => {
            setCropFile(undefined);
            pending.current = undefined;
            show(null);
          }}
        >
          {panel === "Pedido de compra" && (
            <OrderEditor order={order} importJson={json} save={selectOrder} />
          )}
          {panel === "Recortar foto" && cropFile && (
            <PhotoCrop
              file={cropFile}
              submit={(file) => {
                setCropFile(undefined);
                show(null);
                scan.reset({ source: "upload", file });
              }}
            />
          )}
          {panel === "Histórico" && <History view={receive} />}
          {panel === "Usar câmera" && (
            <CameraOptions
              health={health}
              start={(type) => {
                scan.reset({ source: type });
                show(null);
              }}
            />
          )}
          {panel === "Detalhes do webhook" && detail && (
            <>
              <p>
                {detail.delivered ? "Entrega confirmada" : "Falha na entrega"} ·{" "}
                {detail.target === "local" ? "Receptor local" : "Destino externo"}
              </p>
              <pre>{JSON.stringify(detail, null, 2)}</pre>
              <button className="link" onClick={() => show("Histórico")}>
                Ver histórico
                <ChevronRight />
              </button>
            </>
          )}
          {panel === "Integrações" && (
            <div className="help">
              <h3>
                <Webhook />
                Webhook por HTTP POST
              </h3>
              <p>
                {health
                  ? health.webhook === "local"
                    ? "O receptor local está ativo. Configure WEBHOOK_URL no servidor para enviar eventos a outro sistema."
                    : "Destino externo configurado para fotos e câmeras."
                  : "A API não está disponível."}
              </p>
              <p>
                O evento inclui pedido, fornecedor, contagem e diferença. A imagem fica fora do
                envio. Confira o código de resposta no histórico.
              </p>
              <h3>
                <Radio />
                Câmera RTSP
              </h3>
              <p>
                {health?.rtsp
                  ? "Fonte configurada no servidor."
                  : "Defina RTSP_URL no servidor e reinicie a API."}
              </p>
              <button className="btn" onClick={() => show("Histórico")}>
                <CodeXml />
                Ver eventos
              </button>
            </div>
          )}
          {panel === "Como conferir" && (
            <div className="help">
              <p>
                Abra o pedido de compra para importar um JSON. Cada unidade deve corresponder a uma
                caixa. A análise compara o total, sem identificar o conteúdo.
              </p>
              <p>
                Envie uma foto ou use a câmera. Use Recortar foto antes de enviar para isolar o
                lote. Prefira caixas de papelão pardo separadas, vistas de cima, em fundo
                contrastante. Revise as marcações antes de aceitar a entrega.
              </p>
              <p>
                O contorno amarelo tracejado indica uma caixa pequena na foto, próxima à borda ou
                com pontuação baixa. Aproxime a câmera ou reposicione as caixas. Verifique também se
                algum volume ficou sem marcação.
              </p>
              <p>
                A conferência usa o último quadro visível. Em vídeo, três leituras iguais confirmam
                um resultado.
              </p>
              <button className="btn primary" onClick={() => orders()}>
                <ClipboardList />
                Selecionar pedido
              </button>
            </div>
          )}
        </Dialog>
      )}
    </>
  );
}
