import Hls from "hls.js";
import { useEffect, useRef, useState } from "react";
import { canPlayH265, type Camera } from "./lib";

export default function Player({ camera }: { camera: Camera }) {
  const video = useRef<HTMLVideoElement>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const online = camera.live.online;
  const isH265 = camera.live.tracks.some((t) => /265|HEVC/i.test(t));
  const blocked = isH265 && !canPlayH265();

  useEffect(() => {
    const el = video.current;
    if (!el || !online || blocked) return;
    setError("");
    const src = `/api/v1/live/${camera.path}/index.m3u8`;
    let retry: number | undefined;
    const fail = (message: string) => {
      setError(message);
      retry = window.setTimeout(() => setAttempt((n) => n + 1), 5000);
    };
    if (Hls.isSupported()) {
      const hls = new Hls();
      hls.on(Hls.Events.ERROR, (_, data) => {
        if (data.fatal) { hls.destroy(); fail(`Playback error: ${data.details}`); }
      });
      hls.loadSource(src);
      hls.attachMedia(el);
      return () => { clearTimeout(retry); hls.destroy(); };
    }
    el.src = src;
    el.onerror = () => fail("This browser cannot play the stream.");
    return () => { clearTimeout(retry); el.onerror = null; el.removeAttribute("src"); el.load(); };
  }, [camera.path, online, blocked, attempt]);

  const message = !online ? "Camera offline"
    : blocked ? "This browser cannot decode H.265. Try Safari, or a recent Chrome/Edge with hardware HEVC. Recording is not affected."
    : error;

  return (
    <div className="relative aspect-video overflow-hidden rounded bg-black">
      <video ref={video} className="h-full w-full" autoPlay muted playsInline controls />
      {message && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/80 p-4 text-center text-sm text-slate-300">
          {message}
        </div>
      )}
    </div>
  );
}
