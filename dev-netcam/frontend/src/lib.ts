import { useCallback, useEffect, useState } from "react";

export type Camera = {
  id: number; name: string; path: string; notes: string; enabled: boolean;
  record_mode: "duration" | "size"; record_value: string; retention_days: number;
  expected_kbps: number; measured_kbps: number; segment_seconds: number;
  urls: Record<string, string>;
  permissions?: string[]; // set for non-admin users
  live: { online: boolean; kbps: number; readers: number; tracks: string[]; source?: string };
};

export async function api<T = any>(url: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`/api/v1${url}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401 && url !== "/login") window.dispatchEvent(new Event("logged-out"));
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    const text = Array.isArray(detail) ? detail.map((d) => d.msg).join("; ") : detail;
    throw new Error(text || `Request failed (${res.status})`);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

/** Fetch a URL and refresh it every `every` milliseconds. */
export function useData<T>(url: string, every = 5000) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const reload = useCallback(async () => {
    try { setData(await api<T>(url)); setError(""); } catch (e) { setError((e as Error).message); }
  }, [url]);
  useEffect(() => {
    setData(undefined);
    reload();
    const timer = setInterval(reload, every);
    return () => clearInterval(timer);
  }, [reload, every]);
  return { data, error, reload };
}

export const bytes = (n: number) =>
  n >= 1e9 ? `${(n / 1e9).toFixed(2)} GB` : `${(n / 1e6).toFixed(1)} MB`;
export const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString() : "-");

export const canPlayH265 = (): boolean =>
  typeof MediaSource !== "undefined"
    ? MediaSource.isTypeSupported('video/mp4; codecs="hvc1.1.6.L93.B0"')
    : document.createElement("video").canPlayType('video/mp4; codecs="hvc1.1.6.L93.B0"') !== "";
