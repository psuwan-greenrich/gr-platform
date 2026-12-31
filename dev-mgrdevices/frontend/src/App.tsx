import React, { useCallback, useEffect, useState } from 'react';
import {
  Cpu,
  Database,
  LogOut,
  Plus,
  Radar,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { api, getToken, setToken } from './api';
import type { Device, DeviceType, DiscoveredDevice, Me, Project } from './types';

type Tab = 'devices' | 'scanner' | 'types';

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [username, setUsername] = useState('psuwan');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState('');
  const [tab, setTab] = useState<Tab>('devices');
  const [notice, setNotice] = useState('');

  const [projects, setProjects] = useState<Project[]>([]);
  const [deviceTypes, setDeviceTypes] = useState<DeviceType[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [discovered, setDiscovered] = useState<DiscoveredDevice[]>([]);
  const [scanning, setScanning] = useState(false);

  const [filterSiteId, setFilterSiteId] = useState('');
  const [filterCategory, setFilterCategory] = useState('');

  const [newProject, setNewProject] = useState({ code: '', site_key: '', name: '', province: '' });
  const [newDevice, setNewDevice] = useState({
    site_id: '',
    device_type_id: '',
    device_key: '',
    name: '',
    mqtt_topic: '',
    serial_number: '',
  });
  const [newType, setNewType] = useState({ code: '', name: '', category: 'GATEWAY', description: '' });
  const [scanChoice, setScanChoice] = useState<Record<string, { typeId: string; siteId: string; name: string }>>({});

  const loadAll = useCallback(async () => {
    const [pList, dtList, devList] = await Promise.all([
      api<Project[]>('/projects'),
      api<DeviceType[]>('/device-types'),
      api<Device[]>('/devices'),
    ]);
    setProjects(pList);
    setDeviceTypes(dtList);
    setDevices(devList);
  }, []);

  const runScan = useCallback(async () => {
    setScanning(true);
    try {
      const rows = await api<DiscoveredDevice[]>('/scan/unregistered');
      setDiscovered(rows);
      const defaults: Record<string, { typeId: string; siteId: string; name: string }> = {};
      for (const r of rows) {
        const dt = deviceTypes.find((d) => d.code === r.suggested_type_code) ?? deviceTypes[0];
        defaults[r.mqtt_topic] = {
          typeId: dt?.id ?? '',
          siteId: r.existing_site_id ?? '',
          name: `${r.suggested_device_key} (${r.suggested_site_key})`,
        };
      }
      setScanChoice(defaults);
    } finally {
      setScanning(false);
    }
  }, [deviceTypes]);

  useEffect(() => {
    if (!getToken()) return;
    api<Me>('/auth/me')
      .then((u) => {
        setMe(u);
        return loadAll();
      })
      .catch(() => setToken(null));
  }, [loadAll]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthError('');
    try {
      const res = await api<{ access_token: string }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      setToken(res.access_token);
      const user = await api<Me>('/auth/me');
      setMe(user);
      await loadAll();
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Login failed');
    }
  }

  async function runAction(fn: () => Promise<void>, msg: string) {
    setNotice('');
    try {
      await fn();
      await loadAll();
      setNotice(msg);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Operation failed');
    }
  }

  if (!me) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
        <form
          onSubmit={handleLogin}
          className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-2xl space-y-5"
        >
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-amber-500/15 p-3 text-amber-400">
              <Cpu className="h-7 w-7" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">GreenRich Devices</h1>
              <p className="text-sm text-slate-400">Project Devices &amp; Database Discovery</p>
            </div>
          </div>
          {authError && (
            <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 px-3 py-2 text-sm text-rose-300">
              {authError}
            </div>
          )}
          <div className="space-y-3">
            <label className="block text-sm text-slate-300">
              Username
              <input
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
              />
            </label>
            <label className="block text-sm text-slate-300">
              Password
              <input
                type="password"
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </label>
          </div>
          <button
            type="submit"
            className="w-full rounded-lg bg-amber-600 hover:bg-amber-500 py-2.5 font-semibold text-white transition"
          >
            Sign In
          </button>
        </form>
      </div>
    );
  }

  const filteredDevices = devices.filter((d) => {
    if (filterSiteId && d.site_id !== filterSiteId) return false;
    if (filterCategory && d.category !== filterCategory) return false;
    return true;
  });

  const categories = Array.from(new Set(deviceTypes.map((dt) => dt.category)));

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto max-w-7xl px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Cpu className="h-7 w-7 text-amber-400" />
            <div>
              <h1 className="text-lg font-bold text-white">GreenRich Devices Management</h1>
              <p className="text-xs text-slate-400">
                Manage Project Devices (IIoT Gateway, Inverter, Solar Panel) &amp; Scan Unregistered DB Telemetry
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setTab('devices')}
              className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 ${
                tab === 'devices' ? 'bg-amber-600 text-white' : 'bg-slate-800 text-slate-300'
              }`}
            >
              <Cpu className="h-4 w-4" /> Project Devices ({devices.length})
            </button>
            <button
              onClick={() => {
                setTab('scanner');
                void runScan();
              }}
              className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 ${
                tab === 'scanner' ? 'bg-emerald-600 text-white' : 'bg-slate-800 text-slate-300'
              }`}
            >
              <Radar className="h-4 w-4" /> DB Discovery Scanner
            </button>
            <button
              onClick={() => setTab('types')}
              className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 ${
                tab === 'types' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300'
              }`}
            >
              <Database className="h-4 w-4" /> Device Types ({deviceTypes.length})
            </button>
            <button
              onClick={() => {
                setToken(null);
                setMe(null);
              }}
              className="ml-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm flex items-center gap-1"
            >
              <LogOut className="h-4 w-4" /> {me.username}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6 space-y-6">
        {notice && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-200">
            {notice}
          </div>
        )}

        {tab === 'devices' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Create Project / Site */}
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                <h2 className="font-semibold text-white">Projects / Sites ({projects.length})</h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runAction(async () => {
                      await api('/projects', { method: 'POST', body: JSON.stringify(newProject) });
                      setNewProject({ code: '', site_key: '', name: '', province: '' });
                    }, 'Project created');
                  }}
                  className="grid grid-cols-2 gap-2"
                >
                  <input
                    placeholder="Project Code (e.g. PRJ-01)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newProject.code}
                    onChange={(e) => setNewProject({ ...newProject, code: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Site Key (MQTT prefix)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newProject.site_key}
                    onChange={(e) => setNewProject({ ...newProject, site_key: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Project Name"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm col-span-2"
                    value={newProject.name}
                    onChange={(e) => setNewProject({ ...newProject, name: e.target.value })}
                    required
                  />
                  <button
                    type="submit"
                    className="col-span-2 rounded-lg bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-sm font-medium"
                  >
                    + Add Project Site
                  </button>
                </form>
              </section>

              {/* Register Device Manually */}
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                <h2 className="font-semibold text-white">Register Project Device</h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runAction(async () => {
                      await api('/devices', {
                        method: 'POST',
                        body: JSON.stringify({
                          ...newDevice,
                          mqtt_topic: newDevice.mqtt_topic || null,
                        }),
                      });
                      setNewDevice({
                        site_id: newDevice.site_id,
                        device_type_id: newDevice.device_type_id,
                        device_key: '',
                        name: '',
                        mqtt_topic: '',
                        serial_number: '',
                      });
                    }, 'Device registered');
                  }}
                  className="grid grid-cols-2 gap-2"
                >
                  <select
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newDevice.site_id}
                    onChange={(e) => setNewDevice({ ...newDevice, site_id: e.target.value })}
                    required
                  >
                    <option value="">Select Project...</option>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.site_key})
                      </option>
                    ))}
                  </select>
                  <select
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newDevice.device_type_id}
                    onChange={(e) => setNewDevice({ ...newDevice, device_type_id: e.target.value })}
                    required
                  >
                    <option value="">Select Device Type...</option>
                    {deviceTypes.map((dt) => (
                      <option key={dt.id} value={dt.id}>
                        [{dt.category}] {dt.name}
                      </option>
                    ))}
                  </select>
                  <input
                    placeholder="Device Key (e.g. GW-01, INV-01)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newDevice.device_key}
                    onChange={(e) => setNewDevice({ ...newDevice, device_key: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Device Name"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newDevice.name}
                    onChange={(e) => setNewDevice({ ...newDevice, name: e.target.value })}
                    required
                  />
                  <input
                    placeholder="MQTT Topic (optional, defaults site_key/device_key)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newDevice.mqtt_topic}
                    onChange={(e) => setNewDevice({ ...newDevice, mqtt_topic: e.target.value })}
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-amber-600 hover:bg-amber-500 px-3 py-1.5 text-sm font-medium flex items-center justify-center gap-1"
                  >
                    <Plus className="h-4 w-4" /> Register Device
                  </button>
                </form>
              </section>
            </div>

            {/* Devices Inventory Table */}
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-semibold text-white">Registered Devices ({filteredDevices.length})</h2>
                <div className="flex gap-2">
                  <select
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={filterSiteId}
                    onChange={(e) => setFilterSiteId(e.target.value)}
                  >
                    <option value="">All Projects</option>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                  <select
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={filterCategory}
                    onChange={(e) => setFilterCategory(e.target.value)}
                  >
                    <option value="">All Categories</option>
                    {categories.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2 pr-4">Device</th>
                      <th className="py-2 pr-4">Project</th>
                      <th className="py-2 pr-4">Category / Type</th>
                      <th className="py-2 pr-4">MQTT Topic</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {filteredDevices.map((d) => (
                      <tr key={d.id}>
                        <td className="py-2.5 pr-4">
                          <div className="font-medium text-white">{d.name}</div>
                          <div className="text-xs font-mono text-slate-400">{d.device_key}</div>
                        </td>
                        <td className="py-2.5 pr-4 text-slate-300">{d.site_name}</td>
                        <td className="py-2.5 pr-4">
                          <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-amber-300">
                            {d.category}
                          </span>{' '}
                          <span className="text-xs text-slate-400">{d.device_type_name}</span>
                        </td>
                        <td className="py-2.5 pr-4 font-mono text-xs text-slate-300">{d.mqtt_topic}</td>
                        <td className="py-2.5 pr-4">
                          <span
                            className={`rounded px-2 py-0.5 text-xs font-semibold ${
                              d.status === 'ONLINE'
                                ? 'bg-emerald-500/20 text-emerald-300'
                                : 'bg-slate-800 text-slate-400'
                            }`}
                          >
                            {d.status}
                          </span>
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            onClick={() =>
                              void runAction(
                                () => api(`/devices/${d.id}`, { method: 'DELETE' }),
                                `Deleted ${d.name}`
                              )
                            }
                            className="text-slate-500 hover:text-rose-400"
                          >
                            <Trash2 className="h-4 w-4 inline" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        )}

        {tab === 'scanner' && (
          <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold text-white flex items-center gap-2">
                  <Radar className="h-5 w-5 text-emerald-400" /> Unregistered Devices in Database (`mqtt_consumer`)
                </h2>
                <p className="text-xs text-slate-400">
                  Scans incoming MQTT/Telegraf telemetry in PostgreSQL for device topics not yet registered in any project.
                </p>
              </div>
              <button
                onClick={() => void runScan()}
                disabled={scanning}
                className="rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2 text-sm font-medium flex items-center gap-2"
              >
                <RefreshCw className={`h-4 w-4 ${scanning ? 'animate-spin' : ''}`} />
                {scanning ? 'Scanning...' : 'Scan Database Now'}
              </button>
            </div>

            {discovered.length === 0 ? (
              <p className="text-sm text-slate-400 py-6">
                No unregistered device topics found in `mqtt_consumer`.
              </p>
            ) : (
              <div className="space-y-3">
                {discovered.map((item) => {
                  const ch = scanChoice[item.mqtt_topic] ?? {
                    typeId: deviceTypes[0]?.id ?? '',
                    siteId: item.existing_site_id ?? '',
                    name: item.suggested_device_key,
                  };
                  return (
                    <div
                      key={item.mqtt_topic}
                      className="rounded-lg border border-slate-800 bg-slate-950 p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
                    >
                      <div className="space-y-1">
                        <div className="font-mono text-sm font-semibold text-emerald-400">
                          {item.mqtt_topic}
                        </div>
                        <div className="text-xs text-slate-400">
                          Messages: {item.message_count} • Last seen:{' '}
                          {new Date(item.last_seen_at).toLocaleString()}
                          {item.sample_pv_power !== null && ` • PV: ${item.sample_pv_power} kW`}
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <input
                          className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs"
                          value={ch.name}
                          onChange={(e) =>
                            setScanChoice({
                              ...scanChoice,
                              [item.mqtt_topic]: { ...ch, name: e.target.value },
                            })
                          }
                          placeholder="Device Name"
                        />
                        <select
                          className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs"
                          value={ch.typeId}
                          onChange={(e) =>
                            setScanChoice({
                              ...scanChoice,
                              [item.mqtt_topic]: { ...ch, typeId: e.target.value },
                            })
                          }
                        >
                          {deviceTypes.map((dt) => (
                            <option key={dt.id} value={dt.id}>
                              [{dt.category}] {dt.name}
                            </option>
                          ))}
                        </select>
                        <select
                          className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs"
                          value={ch.siteId}
                          onChange={(e) =>
                            setScanChoice({
                              ...scanChoice,
                              [item.mqtt_topic]: { ...ch, siteId: e.target.value },
                            })
                          }
                        >
                          <option value="">
                            Auto-create site ({item.suggested_site_key})
                          </option>
                          {projects.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.name} ({p.site_key})
                            </option>
                          ))}
                        </select>
                        <button
                          onClick={() =>
                            void runAction(async () => {
                              await api('/scan/register', {
                                method: 'POST',
                                body: JSON.stringify([
                                  {
                                    mqtt_topic: item.mqtt_topic,
                                    site_id: ch.siteId || null,
                                    site_key: item.suggested_site_key,
                                    device_type_id: ch.typeId,
                                    device_key: item.suggested_device_key,
                                    name: ch.name,
                                    auto_create_site: true,
                                  },
                                ]),
                              });
                              await runScan();
                            }, `Adopted ${item.mqtt_topic}`)
                          }
                          className="rounded bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-white"
                        >
                          Register to Project
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        )}

        {tab === 'types' && (
          <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
            <h2 className="font-semibold text-white">Device Types &amp; Categories</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void runAction(async () => {
                  await api('/device-types', { method: 'POST', body: JSON.stringify(newType) });
                  setNewType({ code: '', name: '', category: 'GATEWAY', description: '' });
                }, 'Device type added');
              }}
              className="grid grid-cols-1 md:grid-cols-4 gap-2"
            >
              <input
                placeholder="Code (e.g. battery_bms)"
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                value={newType.code}
                onChange={(e) => setNewType({ ...newType, code: e.target.value })}
                required
              />
              <input
                placeholder="Display Name"
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                value={newType.name}
                onChange={(e) => setNewType({ ...newType, name: e.target.value })}
                required
              />
              <select
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                value={newType.category}
                onChange={(e) => setNewType({ ...newType, category: e.target.value })}
              >
                <option value="GATEWAY">GATEWAY</option>
                <option value="INVERTER">INVERTER</option>
                <option value="SOLAR_PANEL">SOLAR_PANEL</option>
                <option value="METER">METER</option>
                <option value="SENSOR">SENSOR</option>
                <option value="CAMERA">CAMERA</option>
                <option value="BATTERY">BATTERY</option>
              </select>
              <button
                type="submit"
                className="rounded-lg bg-sky-600 hover:bg-sky-500 px-3 py-1.5 text-sm font-medium"
              >
                + Add Device Type
              </button>
            </form>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {deviceTypes.map((dt) => (
                <div key={dt.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-white">{dt.name}</span>
                    <span className="text-xs rounded bg-slate-800 px-2 py-0.5 text-amber-300">
                      {dt.category}
                    </span>
                  </div>
                  <div className="text-xs font-mono text-slate-400 mt-1">{dt.code}</div>
                  <p className="text-xs text-slate-500 mt-1">{dt.description}</p>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
