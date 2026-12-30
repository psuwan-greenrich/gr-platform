import { type FormEvent, type JSX, StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Cameras from "./Cameras";
import "./index.css";
import { api, useData } from "./lib";
import { Live, Recordings, Storage } from "./Pages";

import Users from "./Users";

const adminTabs = { Cameras, Live, Recordings, Storage, Users };
const userTabs = { Live, Recordings };
type Me = { username: string; is_admin: boolean };

function Login() {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try { await api("/login", "POST", { username, password }); location.reload(); }
    catch (err) { setError((err as Error).message); }
  };
  return (
    <form onSubmit={submit} className="card mx-auto mt-24 max-w-xs space-y-3">
      <h1 className="font-semibold">4G Surveillance</h1>
      <input className="field" aria-label="Username" value={username} onChange={(e) => setUsername(e.target.value)} />
      <input className="field" aria-label="Password" type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} />
      {error && <p className="text-sm text-red-400">{error}</p>}
      <button className="btn w-full">Sign in</button>
    </form>
  );
}

async function changePassword() {
  const current = prompt("Current password");
  const next = current && prompt("New password (at least 10 characters)");
  if (!current || !next) return;
  try { await api("/me/password", "POST", { current, new: next }); alert("Changed. Sign in again."); location.reload(); }
  catch (e) { alert((e as Error).message); }
}

function Shell({ me }: { me: Me }) {
  const tabs: Record<string, () => JSX.Element> = me.is_admin ? adminTabs : userTabs;
  const [tab, setTab] = useState(Object.keys(tabs)[0]);
  const { data: status } = useData<any>("/status");
  const Page = tabs[tab];
  const warnings = status && me.is_admin ? [
    !status.mediamtx_ok && `MediaMTX unreachable: ${status.mediamtx_error || "waiting for first check"}`,
    status.auth_mismatch && `Auth settings disagree: app expects ${status.stream_auth ? "HTTP auth" : "open mode"}, MediaMTX uses "${status.auth_method}".`,
    !status.stream_auth && "Stream authentication is OFF. Anyone who can reach the ingest ports may push. Use for testing only.",
    status.disk.level !== "ok" && `Disk ${status.disk.level}: ${status.disk.percent}% used.`,
  ].filter(Boolean) : [];
  return (
    <div className="mx-auto max-w-7xl p-3">
      <nav className="mb-3 flex flex-wrap items-center gap-2">
        <b className="mr-2">4G Surveillance</b>
        {Object.keys(tabs).map((t) => (
          <button key={t} className={t === tab ? "btn" : "btn-alt"} onClick={() => setTab(t)}>{t}</button>
        ))}
        <span className="ml-auto text-sm text-slate-400">{me.username}</span>
        {!me.is_admin && <button className="btn-alt" onClick={changePassword}>Password</button>}
        <button className="btn-alt" onClick={async () => { await api("/logout", "POST"); location.reload(); }}>Sign out</button>
      </nav>
      {warnings.map((w) => <p key={String(w)} className="mb-2 rounded border border-amber-700 bg-amber-950/50 p-2 text-sm">{w}</p>)}
      <Page />
    </div>
  );
}

function App() {
  const [me, setMe] = useState<Me | null>();
  useEffect(() => {
    const out = () => setMe(null);
    window.addEventListener("logged-out", out);
    api<Me>("/me").then(setMe).catch(out);
    return () => window.removeEventListener("logged-out", out);
  }, []);
  if (me === undefined) return <p className="p-4">Loading…</p>;
  return me ? <Shell me={me} /> : <Login />;
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
