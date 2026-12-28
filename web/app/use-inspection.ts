import { useEffect, useRef, useState } from "react";
import { preparePhoto } from "./photo";
import { capture, Delivery, Health, Order, request, Result, Source } from "./inspection";

type Input = { source?: Source; file?: File; order?: Order; run: number };
const initial: Input = { run: 0 };
type Frame = { url: string; result: Result };

export function useInspection() {
  const [input, setInput] = useState(initial);
  const [frame, setFrame] = useState<Frame>();
  const [error, setError] = useState("");
  const [health, setHealth] = useState<Health | null>(null);
  const [events, setEvents] = useState<Delivery[]>([]);
  const [stopped, setStopped] = useState(false);
  const session = useRef("");
  const { source, file, order, run } = input;
  const live = source === "webcam" || source === "rtsp";
  const busy = !!source && !frame && !error && !stopped;

  useEffect(() => {
    function check() {
      request("/api/health", { signal: AbortSignal.timeout(5000) })
        .then((r) => r.json())
        .then(setHealth)
        .catch(() => setHealth(null));
    }
    check();
    const timer = setInterval(check, 15000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    session.current = crypto.randomUUID();
    setEvents([]);
  }, [run]);

  useEffect(() => {
    if (!frame?.url.startsWith("blob:")) return;
    const url = frame.url;
    return () => URL.revokeObjectURL(url);
  }, [frame]);

  useEffect(() => {
    if (stopped || !order || !source) return;
    const mode = source;
    const control = new AbortController();
    const { signal } = control;
    let timer: ReturnType<typeof setTimeout>;
    let stream: MediaStream | undefined;
    const video = document.createElement("video");
    function stop() {
      stream?.getTracks().forEach((track) => track.stop());
    }
    async function read() {
      try {
        let image: Blob;
        if (mode === "webcam") {
          if (!stream) {
            if (!navigator.mediaDevices?.getUserMedia)
              throw new Error("Abra em localhost ou HTTPS para usar a webcam.");
            stream = await navigator.mediaDevices.getUserMedia({
              video: { facingMode: "environment", width: { ideal: 1440 } },
              audio: false,
            });
            if (signal.aborted) return stop();
            video.srcObject = stream;
            video.muted = video.playsInline = true;
            await video.play();
          }
          if (
            !stream.getVideoTracks()[0]?.enabled ||
            stream.getVideoTracks()[0].readyState === "ended"
          )
            throw new Error("Sinal da câmera interrompido.");
          image = await capture(video);
        } else if (mode === "rtsp") image = await (await request("/api/rtsp", { signal })).blob();
        else if (file) image = await preparePhoto(file);
        else throw new Error("Escolha uma imagem.");
        if (signal.aborted) return;
        if (image.size > 8388608) throw new Error("Escolha uma imagem de até 8 MB.");
        const data = new FormData();
        data.set("image", image, "frame.jpg");
        data.set("source", mode);
        data.set("order", JSON.stringify(order));
        data.set("session", session.current);
        const response = await request("/api/inspect", { method: "POST", body: data, signal });
        const result: Result = await response.json();
        if (signal.aborted) return;
        setFrame({ url: URL.createObjectURL(image), result });
        if (result.event) setEvents((list) => [result.event!, ...list].slice(0, 8));
        if (live) timer = setTimeout(read, source === "webcam" ? 270 : 700);
      } catch (e) {
        if (signal.aborted) return;
        stop();
        setFrame(undefined);
        setError(
          e instanceof DOMException
            ? "Webcam indisponível. Confira a permissão e o dispositivo."
            : e instanceof Error && !(e instanceof TypeError)
              ? e.message
              : "Confira a conexão com a API e tente de novo.",
        );
      }
    }
    read();
    return () => {
      control.abort();
      clearTimeout(timer);
      stop();
    };
  }, [source, order, file, live, run, stopped]);

  function reset(value: Omit<Input, "run">) {
    setError("");
    setFrame(undefined);
    setStopped(false);
    setInput({ order, ...value, run: run + 1 });
  }
  return {
    source,
    order,
    health,
    events,
    stopped,
    busy,
    live,
    frame,
    error,
    reset,
    retry: () => reset(input),
    setStopped,
  };
}
