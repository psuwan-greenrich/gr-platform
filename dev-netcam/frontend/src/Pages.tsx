import { useState } from "react";
import { api, bytes, canPlayH265, type Camera, useData, when } from "./lib";
import Player from "./Player";

export function Live() {
  const { data, error, reload } = useData<Camera[]>("/cameras");
  const rename = async (c: Camera) => {
    const name = prompt("Camera name", c.name);
    if (!name) return;
    const notes = prompt("Notes", c.notes) ?? c.notes;
    try { await api(`/cameras/${c.id}/info`, "PATCH", { name, notes }); reload(); }
    catch (e) { alert((e as Error).message); }
  };
  const events = useData<any[]>("/events?limit=15");
  return (
    <div className="space-y-4">
      {error && <p className="text-red-400">{error}</p>}
      {!data && !error && <p>Loading…</p>}
      {data?.length === 0 && <p className="card">No cameras yet, or none assigned to you.</p>}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {data?.filter((c) => c.enabled).map((c) => (
          <div key={c.id} className="card">
            <Player camera={c} />
            <p className="mt-2 text-sm">
              <b>{c.name}</b> · {c.live.online ? `${c.live.kbps} kbps · ${c.live.readers} reader(s) · ${c.live.tracks.join(", ")}` : "offline"}
            </p>
            {c.permissions?.includes("camera.update_info") && (
              <button className="btn-alt mt-1" onClick={() => rename(c)}>Edit name and notes</button>
            )}
          </div>
        ))}
      </div>
      <div className="card">
        <h2 className="mb-2 font-semibold">Recent events</h2>
        {events.data?.length === 0 && <p className="text-sm">No events yet.</p>}
        {events.data?.map((e) => (
          <p key={e.id} className="break-all text-sm text-slate-300">{when(e.at)} · {e.camera} · {e.kind} {e.detail}</p>
        ))}
      </div>
    </div>
  );
}

export function Recordings() {
  const cameras = useData<Camera[]>("/cameras", 30000);
  const [camera, setCamera] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [offset, setOffset] = useState(0);
  const [playing, setPlaying] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);

  const q = new URLSearchParams({ offset: String(offset), limit: "50" });
  if (camera) q.set("camera_id", camera);
  if (from) q.set("start", new Date(from).toISOString());
  if (to) q.set("end", new Date(to).toISOString());
  const { data, error } = useData<{ total: number; items: any[] }>(`/recordings?${q}`, 15000);
  const filter = (fn: (v: string) => void) => (e: { target: { value: string } }) => { fn(e.target.value); setOffset(0); };

  return (
    <div className="space-y-3">
      <div className="card grid gap-2 sm:grid-cols-3">
        <label className="text-xs">Camera
          <select className="field" value={camera} onChange={filter(setCamera)}>
            <option value="">All</option>
            {cameras.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </label>
        <label className="text-xs">From<input type="datetime-local" className="field" value={from} onChange={filter(setFrom)} /></label>
        <label className="text-xs">To<input type="datetime-local" className="field" value={to} onChange={filter(setTo)} /></label>
      </div>
      {!canPlayH265() && <p className="text-sm text-amber-300">This browser cannot preview H.265. Download the file and open it in VLC.</p>}
      {playing && (
        <div className="card">
          <video key={playing} className="max-h-[60vh] w-full" controls autoPlay src={`/api/v1/recordings/${playing}/file`} onError={() => setFailed(true)} />
          {failed && <p className="text-sm text-amber-300">Preview failed. Use Download instead.</p>}
        </div>
      )}
      {error && <p className="text-red-400">{error}</p>}
      {!data && !error && <p>Loading…</p>}
      {data && (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-slate-400"><tr><th>Camera</th><th>Start</th><th>Length (est.)</th><th>Size</th><th>Ended by</th><th /></tr></thead>
            <tbody>
              {data.items.map((r) => (
                <tr key={r.id} className="border-t border-slate-800">
                  <td className="py-1.5">{r.camera}</td>
                  <td>{when(r.start)}</td>
                  <td>{Math.floor(r.seconds / 60)}m {r.seconds % 60}s</td>
                  <td>{bytes(r.size)}</td>
                  <td>{r.complete ? r.reason : "recording"}</td>
                  <td className="space-x-3 whitespace-nowrap text-right text-sky-400">
                    <button onClick={() => { setFailed(false); setPlaying(r.id); }}>Play</button>
                    {r.complete && r.can_download && <a href={`/api/v1/recordings/${r.id}/file?download=true`}>Download</a>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.total === 0 && <p className="py-2 text-sm">No recordings match.</p>}
          <div className="mt-3 flex items-center gap-2 text-sm">
            <button className="btn-alt" disabled={offset === 0} onClick={() => setOffset(offset - 50)}>Previous</button>
            <button className="btn-alt" disabled={offset + 50 >= data.total} onClick={() => setOffset(offset + 50)}>Next</button>
            <span>{data.total} file(s)</span>
          </div>
        </div>
      )}
    </div>
  );
}

export function Storage() {
  const { data, error } = useData<any>("/storage", 15000);
  if (error) return <p className="text-red-400">{error}</p>;
  if (!data) return <p>Loading…</p>;
  const color = { ok: "bg-emerald-500", warning: "bg-amber-500", critical: "bg-red-500" }[data.disk.level as "ok"];
  return (
    <div className="space-y-3">
      <div className="card space-y-2">
        <p><b>Disk {data.disk.percent}% used</b> · {bytes(data.disk.free)} free of {bytes(data.disk.total)}</p>
        <div className="h-3 rounded bg-slate-800"><div className={`h-3 rounded ${color}`} style={{ width: `${data.disk.percent}%` }} /></div>
        {data.disk.level !== "ok" && <p className="text-amber-300">Low disk space: {data.disk.level}.</p>}
        <p className="text-sm">About {bytes(data.bytes_per_day)} per day if all cameras stream continuously
          {data.days_until_full != null && ` · free space lasts about ${data.days_until_full} day(s) without cleanup`}.</p>
        <p className="text-sm">Retention cleanup: {data.retention_enabled ? "on" : "OFF"} · Emergency deletion: {data.emergency_delete_enabled ? "on" : "OFF"}</p>
        <p className="text-sm">Last cleanup: {when(data.last_cleanup)} ({data.last_cleanup_result})</p>
      </div>
      <div className="card overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-slate-400"><tr><th>Camera</th><th>Used</th><th>Files</th><th>Oldest</th><th>Retention</th></tr></thead>
          <tbody>
            {data.cameras.map((c: any) => (
              <tr key={c.name} className="border-t border-slate-800">
                <td className="py-1.5">{c.name}</td><td>{bytes(c.bytes)}</td><td>{c.files}</td><td>{when(c.oldest)}</td><td>{c.retention_days}d</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
