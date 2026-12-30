import { type FormEvent, useState } from "react";
import { api, type Camera, useData } from "./lib";

type User = { id: number; username: string; enabled: boolean; cameras: { camera_id: number; role: string }[] };

export default function Users() {
  const users = useData<User[]>("/users", 30000);
  const cameras = useData<Camera[]>("/cameras", 30000);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function run(action: () => Promise<unknown>) {
    try { await action(); setError(""); await users.reload(); }
    catch (e) { setError((e as Error).message); }
  }

  const create = (e: FormEvent) => {
    e.preventDefault();
    run(async () => {
      await api("/users", "POST", { username, password });
      setUsername(""); setPassword("");
    });
  };

  const assign = (user: User, cameraId: number, role: string) => {
    const others = user.cameras.filter((c) => c.camera_id !== cameraId);
    run(() => api(`/users/${user.id}/cameras`, "PUT", role ? [...others, { camera_id: cameraId, role }] : others));
  };

  return (
    <div className="space-y-3">
      <form onSubmit={create} className="card flex flex-wrap items-end gap-2">
        <label className="text-xs">Username<input className="field" required pattern="[a-z0-9_.\-]{3,32}" title="3-32 lower-case letters, digits, _ . -" value={username} onChange={(e) => setUsername(e.target.value)} /></label>
        <label className="text-xs">Password (10+)<input className="field" type="password" required minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        <button className="btn">Add user</button>
      </form>
      <p className="text-sm text-slate-400">Viewer: live and playback. Operator: also download, event history, and edit name and notes.</p>
      {(error || users.error) && <p className="text-red-400">{error || users.error}</p>}
      {users.data?.length === 0 && <p className="card">No users yet. The admin account is not listed here.</p>}
      {users.data?.map((u) => (
        <div key={u.id} className="card space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <b>{u.username}</b>
            {!u.enabled && <span className="text-sm text-amber-300">disabled</span>}
            <span className="ml-auto flex gap-2">
              <button className="btn-alt" onClick={() => run(() => api(`/users/${u.id}`, "PATCH", { enabled: !u.enabled }))}>{u.enabled ? "Disable" : "Enable"}</button>
              <button className="btn-alt" onClick={() => {
                const next = prompt(`New password for ${u.username} (at least 10 characters)`);
                if (next) run(() => api(`/users/${u.id}`, "PATCH", { password: next }));
              }}>Reset password</button>
              <button className="btn-alt" onClick={() => confirm(`Delete ${u.username}?`) && run(() => api(`/users/${u.id}`, "DELETE"))}>Delete</button>
            </span>
          </div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {cameras.data?.map((c) => (
              <label key={c.id} className="text-xs">{c.name}
                <select className="field" value={u.cameras.find((a) => a.camera_id === c.id)?.role ?? ""} onChange={(e) => assign(u, c.id, e.target.value)}>
                  <option value="">No access</option>
                  <option value="viewer">Viewer</option>
                  <option value="operator">Operator</option>
                </select>
              </label>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
