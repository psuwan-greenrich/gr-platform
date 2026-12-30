import { type FormEvent, useState } from "react";
import { api, type Camera, useData } from "./lib";

const blank = {
  name: "", path: "", notes: "", enabled: true, record_mode: "duration",
  record_value: "15m", retention_days: 7, expected_kbps: 2000,
};

export default function Cameras() {
  const { data, error, reload } = useData<Camera[]>("/cameras");
  const [form, setForm] = useState<typeof blank>(blank);
  const [editing, setEditing] = useState<number | null>(null);
  const [notice, setNotice] = useState("");

  const set = (key: string, value: unknown) => setForm((f) => ({ ...f, [key]: value }));
  const reset = () => { setEditing(null); setForm(blank); };

  async function run(action: () => Promise<string | void>) {
    try { setNotice((await action()) || ""); await reload(); }
    catch (e) { setNotice((e as Error).message); }
  }

  const save = (e: FormEvent) => {
    e.preventDefault();
    run(async () => {
      const res = await api(editing ? `/cameras/${editing}` : "/cameras", editing ? "PUT" : "POST", form);
      reset();
      return [res.password && `Stream password for ${res.path} (shown once): ${res.password}`, res.warning]
        .filter(Boolean).join("  ");
    });
  };

  const edit = (c: Camera) => {
    setEditing(c.id);
    setForm(Object.fromEntries(Object.keys(blank).map((k) => [k, c[k as keyof Camera]])) as typeof blank);
    window.scrollTo(0, 0);
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <form onSubmit={save} className="card space-y-2 self-start">
        <h2 className="font-semibold">{editing ? "Edit camera" : "Add camera"}</h2>
        <label className="block text-xs">Name<input className="field" required value={form.name} onChange={(e) => set("name", e.target.value)} /></label>
        <label className="block text-xs">Path (stream key)<input className="field" required pattern="[A-Za-z0-9_\-]{1,64}" disabled={!!editing} value={form.path} onChange={(e) => set("path", e.target.value)} /></label>
        <label className="block text-xs">Location / 4G notes<input className="field" value={form.notes} onChange={(e) => set("notes", e.target.value)} /></label>
        <label className="block text-xs">Record limit by
          <select className="field" value={form.record_mode}
            onChange={(e) => setForm({ ...form, record_mode: e.target.value, record_value: e.target.value === "size" ? "500MB" : "15m" })}>
            <option value="duration">Duration</option>
            <option value="size">Size (approximate)</option>
          </select>
        </label>
        <label className="block text-xs">{form.record_mode === "size" ? "Target size (50MB to 10GB)" : "Duration (1m to 6h)"}
          <input className="field" required value={form.record_value} onChange={(e) => set("record_value", e.target.value)} />
        </label>
        {form.record_mode === "size" && (
          <>
            <label className="block text-xs">Expected bitrate (kbps)<input className="field" type="number" min={64} value={form.expected_kbps} onChange={(e) => set("expected_kbps", Number(e.target.value))} /></label>
            <p className="text-xs text-amber-300">Size is turned into a segment duration from the bitrate, so files can be larger or smaller than the target.</p>
          </>
        )}
        <label className="block text-xs">Retention (days)<input className="field" type="number" min={1} value={form.retention_days} onChange={(e) => set("retention_days", Number(e.target.value))} /></label>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.enabled} onChange={(e) => set("enabled", e.target.checked)} />Active (record)</label>
        <div className="flex gap-2">
          <button className="btn">Save</button>
          {editing && <button type="button" className="btn-alt" onClick={reset}>Cancel</button>}
        </div>
      </form>

      <div className="space-y-3">
        {notice && <p className="card select-all break-all border-amber-600 text-sm">{notice}</p>}
        {error && <p className="text-red-400">{error}</p>}
        {!data && !error && <p>Loading…</p>}
        {data?.length === 0 && <p className="card">No cameras yet. Add one to get its push URLs.</p>}
        {data?.map((c) => (
          <div key={c.id} className="card space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`h-2.5 w-2.5 rounded-full ${c.live.online ? "bg-emerald-400" : "bg-slate-600"}`} />
              <b>{c.name}</b>
              <span className="text-sm text-slate-400">
                {c.live.online ? `online, ${c.live.kbps} kbps` : "offline"} · {c.record_mode} {c.record_value}
                {c.record_mode === "size" && ` (≈${c.segment_seconds}s)`} · keep {c.retention_days}d
              </span>
              <span className="ml-auto flex gap-2">
                <button className="btn-alt" onClick={() => edit(c)}>Edit</button>
                <button className="btn-alt" onClick={() => confirm("Create a new password? The camera must be updated.") &&
                  run(async () => `New password for ${c.path} (shown once): ${(await api(`/cameras/${c.id}/rotate`, "POST")).password}`)}>New password</button>
                <button className="btn-alt" onClick={() => confirm(`Delete ${c.name}? Video files stay on disk but are no longer listed or cleaned up.`) &&
                  run(() => api(`/cameras/${c.id}`, "DELETE"))}>Delete</button>
              </span>
            </div>
            {c.notes && <p className="text-sm text-slate-400">{c.notes}</p>}
            {Object.entries(c.urls).map(([kind, url]) => (
              <div key={kind} className="flex gap-2 text-xs">
                <span className="w-10 uppercase text-slate-500">{kind}</span>
                <code className="select-all break-all">{url}</code>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
