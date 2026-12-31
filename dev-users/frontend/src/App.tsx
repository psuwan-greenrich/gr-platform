import React, { useCallback, useEffect, useState } from 'react';
import {
  Building2,
  CheckCircle2,
  FolderKanban,
  KeyRound,
  LogOut,
  Plus,
  Shield,
  Trash2,
  Users,
  XCircle,
} from 'lucide-react';
import { api, getToken, setToken } from './api';
import type {
  AccessCheckResult,
  AuditLog,
  Customer,
  OwnerCustomerAssignment,
  OwnerSystemAssignment,
  Permission,
  ProductSystem,
  Project,
  ProjectMember,
  Role,
  User,
} from './types';

type Tab = 'greenrich' | 'customers' | 'simulator';

export function App() {
  const [me, setMe] = useState<User | null>(null);
  const [username, setUsername] = useState('psuwan');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState('');
  const [tab, setTab] = useState<Tab>('greenrich');
  const [notice, setNotice] = useState('');

  // Shared RBAC data
  const [roles, setRoles] = useState<Role[]>([]);
  const [permissions, setPermissions] = useState<Permission[]>([]);

  // Part 1: The GreenRich (Owner)
  const [ownerUsers, setOwnerUsers] = useState<User[]>([]);
  const [systems, setSystems] = useState<ProductSystem[]>([]);
  const [ownerAssignments, setOwnerAssignments] = useState<OwnerSystemAssignment[]>([]);
  const [ownerCustomerAssignments, setOwnerCustomerAssignments] = useState<OwnerCustomerAssignment[]>([]);

  // Part 2: The Customers & Per-Project RBAC
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customerUsers, setCustomerUsers] = useState<User[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [projectMembers, setProjectMembers] = useState<ProjectMember[]>([]);

  // Audit & Simulator
  const [audits, setAudits] = useState<AuditLog[]>([]);
  const [simUserId, setSimUserId] = useState('');
  const [simTargetType, setSimTargetType] = useState<'system' | 'project'>('system');
  const [simSystemCode, setSimSystemCode] = useState('solar_pump');
  const [simProjectId, setSimProjectId] = useState('');
  const [simPerm, setSimPerm] = useState('solar_pump:telemetry:read');
  const [simResult, setSimResult] = useState<AccessCheckResult | null>(null);

  // Forms state
  const [newOwner, setNewOwner] = useState({
    username: '',
    email: '',
    full_name: '',
    job_title: '',
    password: '',
  });
  const [newAssign, setNewAssign] = useState({ user_id: '', system_id: '', role_id: '' });
  const [newOwnerCustAssign, setNewOwnerCustAssign] = useState({
    user_id: '',
    customer_id: '',
    role_id: '',
  });
  const [newCustomer, setNewCustomer] = useState({
    code: '',
    name: '',
    contact_email: '',
    contact_phone: '',
  });
  const [newCustUser, setNewCustUser] = useState({
    customer_id: '',
    username: '',
    email: '',
    full_name: '',
    job_title: '',
    password: '',
  });
  const [newProject, setNewProject] = useState({
    customer_id: '',
    code: '',
    site_key: '',
    name: '',
    location: '',
    system_codes: ['solar_pump'] as string[],
  });
  const [newProjMember, setNewProjMember] = useState({ user_id: '', role_id: '' });

  const loadAll = useCallback(async () => {
    const [rList, pList, oUsers, sysList, oAssign, ocAssign, cList, cuList, projList, auditList] =
      await Promise.all([
        api<Role[]>('/roles'),
        api<Permission[]>('/permissions'),
        api<User[]>('/greenrich/users'),
        api<ProductSystem[]>('/greenrich/systems'),
        api<OwnerSystemAssignment[]>('/greenrich/assignments'),
        api<OwnerCustomerAssignment[]>('/greenrich/customer-assignments'),
        api<Customer[]>('/customers'),
        api<User[]>('/customers/users'),
        api<Project[]>('/projects'),
        api<AuditLog[]>('/audit-logs?limit=30'),
      ]);
    setRoles(rList);
    setPermissions(pList);
    setOwnerUsers(oUsers);
    setSystems(sysList);
    setOwnerAssignments(oAssign);
    setOwnerCustomerAssignments(ocAssign);
    setCustomers(cList);
    setCustomerUsers(cuList);
    setProjects(projList);
    setAudits(auditList);
    if (projList.length > 0 && !selectedProjectId) {
      setSelectedProjectId(projList[0].id);
      setSimProjectId(projList[0].id);
    }
  }, [selectedProjectId]);

  const loadProjectMembers = useCallback(async (projId: string) => {
    if (!projId) {
      setProjectMembers([]);
      return;
    }
    const members = await api<ProjectMember[]>(`/projects/${projId}/members`);
    setProjectMembers(members);
  }, []);

  useEffect(() => {
    if (!getToken()) return;
    api<User>('/auth/me')
      .then((u) => {
        setMe(u);
        return loadAll();
      })
      .catch(() => setToken(null));
  }, [loadAll]);

  useEffect(() => {
    if (me && selectedProjectId) {
      loadProjectMembers(selectedProjectId).catch(() => {});
    }
  }, [me, selectedProjectId, loadProjectMembers]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthError('');
    try {
      const res = await api<{ access_token: string }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      setToken(res.access_token);
      const user = await api<User>('/auth/me');
      setMe(user);
      await loadAll();
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Login failed');
    }
  }

  function handleLogout() {
    setToken(null);
    setMe(null);
  }

  async function runAction(fn: () => Promise<void>, msg: string) {
    setNotice('');
    try {
      await fn();
      await loadAll();
      if (selectedProjectId) await loadProjectMembers(selectedProjectId);
      setNotice(msg);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Action failed');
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
            <div className="rounded-xl bg-emerald-500/15 p-3 text-emerald-400">
              <Shield className="h-7 w-7" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">GreenRich RBAC</h1>
              <p className="text-sm text-slate-400">Owner Systems &amp; Customer Projects</p>
            </div>
          </div>
          {authError && (
            <div className="rounded-lg bg-rose-500/10 border border-rose-500/30 px-3 py-2 text-sm text-rose-300">
              {authError}
            </div>
          )}
          <div className="space-y-3">
            <label className="block text-sm text-slate-300">
              Username or Email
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
            className="w-full rounded-lg bg-emerald-600 hover:bg-emerald-500 py-2.5 font-semibold text-white transition"
          >
            Sign In
          </button>
        </form>
      </div>
    );
  }

  const ownerRoles = roles.filter((r) => r.scope === 'owner' || r.scope === 'both');
  const projectRoles = roles.filter((r) => r.scope === 'project' || r.scope === 'both');
  const selectedProject = projects.find((p) => p.id === selectedProjectId) ?? null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto max-w-7xl px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Shield className="h-7 w-7 text-emerald-400" />
            <div>
              <h1 className="text-lg font-bold text-white">GreenRich User &amp; RBAC Center</h1>
              <p className="text-xs text-slate-400">
                Two-Part Access Control: The GreenRich (Owner Systems) &amp; The Customers (Per-Project RBAC)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setTab('greenrich')}
              className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 ${
                tab === 'greenrich'
                  ? 'bg-emerald-600 text-white'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              <Shield className="h-4 w-4" /> The GreenRich (Owner)
            </button>
            <button
              onClick={() => setTab('customers')}
              className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 ${
                tab === 'customers'
                  ? 'bg-sky-600 text-white'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              <Building2 className="h-4 w-4" /> The Customers (Projects)
            </button>
            <button
              onClick={() => setTab('simulator')}
              className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 ${
                tab === 'simulator'
                  ? 'bg-violet-600 text-white'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              <KeyRound className="h-4 w-4" /> Access &amp; Audit
            </button>
            <button
              onClick={handleLogout}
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

        {tab === 'greenrich' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* GreenRich Owner Users */}
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-semibold text-white flex items-center gap-2">
                    <Users className="h-5 w-5 text-emerald-400" /> GreenRich Owner Staff ({ownerUsers.length})
                  </h2>
                </div>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runAction(async () => {
                      await api('/users', {
                        method: 'POST',
                        body: JSON.stringify({ ...newOwner, user_type: 'greenrich' }),
                      });
                      setNewOwner({ username: '', email: '', full_name: '', job_title: '', password: '' });
                    }, 'GreenRich staff user created');
                  }}
                  className="grid grid-cols-2 gap-2"
                >
                  <input
                    placeholder="Username"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newOwner.username}
                    onChange={(e) => setNewOwner({ ...newOwner, username: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Email"
                    type="email"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newOwner.email}
                    onChange={(e) => setNewOwner({ ...newOwner, email: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Full Name"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newOwner.full_name}
                    onChange={(e) => setNewOwner({ ...newOwner, full_name: e.target.value })}
                  />
                  <input
                    placeholder="Job Title (e.g. Product Engineer)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newOwner.job_title}
                    onChange={(e) => setNewOwner({ ...newOwner, job_title: e.target.value })}
                  />
                  <input
                    placeholder="Password (min 8 chars)"
                    type="password"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newOwner.password}
                    onChange={(e) => setNewOwner({ ...newOwner, password: e.target.value })}
                    required
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 text-sm font-medium flex items-center justify-center gap-1"
                  >
                    <Plus className="h-4 w-4" /> Add Owner User
                  </button>
                </form>

                <div className="divide-y divide-slate-800 max-h-64 overflow-y-auto">
                  {ownerUsers.map((u) => (
                    <div key={u.id} className="py-2.5 flex items-center justify-between text-sm">
                      <div>
                        <span className="font-medium text-white">{u.username}</span>{' '}
                        <span className="text-slate-400">({u.full_name || u.email})</span>
                        {u.is_superuser && (
                          <span className="ml-2 rounded bg-amber-500/20 px-1.5 py-0.5 text-xs text-amber-300">
                            Thanos
                          </span>
                        )}
                        <div className="text-xs text-slate-500">{u.job_title || 'GreenRich Staff'}</div>
                      </div>
                      {!u.is_superuser && (
                        <button
                          onClick={() =>
                            void runAction(
                              () => api(`/users/${u.id}`, { method: 'DELETE' }),
                              `Deleted ${u.username}`
                            )
                          }
                          className="text-slate-500 hover:text-rose-400"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </section>

              {/* GreenRich Products / Systems */}
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
                <h2 className="font-semibold text-white">GreenRich Products &amp; Systems ({systems.length})</h2>
                <div className="space-y-2.5 max-h-80 overflow-y-auto">
                  {systems.map((s) => (
                    <div key={s.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-emerald-400">{s.name}</span>
                        <span className="font-mono text-xs bg-slate-800 px-2 py-0.5 rounded">{s.code}</span>
                      </div>
                      <p className="text-xs text-slate-400 mt-1">{s.description}</p>
                    </div>
                  ))}
                </div>
              </section>
            </div>

            {/* System RBAC Assignments */}
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
              <h2 className="font-semibold text-white">
                Owner System RBAC Assignments (Assign GreenRich Staff to Products/Systems)
              </h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void runAction(async () => {
                    await api('/greenrich/assignments', {
                      method: 'POST',
                      body: JSON.stringify(newAssign),
                    });
                  }, 'System RBAC assigned');
                }}
                className="grid grid-cols-1 md:grid-cols-4 gap-3"
              >
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newAssign.user_id}
                  onChange={(e) => setNewAssign({ ...newAssign, user_id: e.target.value })}
                  required
                >
                  <option value="">Select GreenRich User...</option>
                  {ownerUsers.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.username} ({u.full_name || u.job_title})
                    </option>
                  ))}
                </select>
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newAssign.system_id}
                  onChange={(e) => setNewAssign({ ...newAssign, system_id: e.target.value })}
                  required
                >
                  <option value="">Select Product/System...</option>
                  {systems.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.code})
                    </option>
                  ))}
                </select>
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newAssign.role_id}
                  onChange={(e) => setNewAssign({ ...newAssign, role_id: e.target.value })}
                  required
                >
                  <option value="">Select Owner Role...</option>
                  {ownerRoles.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2 text-sm font-medium"
                >
                  Assign System RBAC
                </button>
              </form>

              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2 pr-4">User</th>
                      <th className="py-2 pr-4">Product / System</th>
                      <th className="py-2 pr-4">Role</th>
                      <th className="py-2 pr-4">Effective Permissions</th>
                      <th className="py-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {ownerAssignments.map((a) => (
                      <tr key={a.id}>
                        <td className="py-2.5 pr-4 font-medium text-white">{a.username}</td>
                        <td className="py-2.5 pr-4 text-emerald-300">{a.system_name}</td>
                        <td className="py-2.5 pr-4">
                          <span className="rounded bg-slate-800 px-2 py-0.5 text-xs">{a.role_name}</span>
                        </td>
                        <td className="py-2.5 pr-4 text-xs text-slate-400">
                          {a.effective_permissions.length} permissions
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            onClick={() =>
                              void runAction(
                                () => api(`/greenrich/assignments/${a.id}`, { method: 'DELETE' }),
                                'Removed system assignment'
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

            {/* Owner Customer RBAC Assignments */}
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
              <h2 className="font-semibold text-white">
                Owner Customer RBAC Assignments (Assign GreenRich Staff to Take Care of Customers)
              </h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void runAction(async () => {
                    await api('/greenrich/customer-assignments', {
                      method: 'POST',
                      body: JSON.stringify(newOwnerCustAssign),
                    });
                  }, 'Owner customer RBAC assigned');
                }}
                className="grid grid-cols-1 md:grid-cols-4 gap-3"
              >
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newOwnerCustAssign.user_id}
                  onChange={(e) =>
                    setNewOwnerCustAssign({ ...newOwnerCustAssign, user_id: e.target.value })
                  }
                  required
                >
                  <option value="">Select GreenRich User...</option>
                  {ownerUsers.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.username} ({u.full_name || u.job_title})
                    </option>
                  ))}
                </select>
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newOwnerCustAssign.customer_id}
                  onChange={(e) =>
                    setNewOwnerCustAssign({ ...newOwnerCustAssign, customer_id: e.target.value })
                  }
                  required
                >
                  <option value="">Select Customer...</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code})
                    </option>
                  ))}
                </select>
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newOwnerCustAssign.role_id}
                  onChange={(e) =>
                    setNewOwnerCustAssign({ ...newOwnerCustAssign, role_id: e.target.value })
                  }
                  required
                >
                  <option value="">Select Owner Role...</option>
                  {ownerRoles.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2 text-sm font-medium"
                >
                  Assign Customer
                </button>
              </form>

              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2 pr-4">GreenRich User</th>
                      <th className="py-2 pr-4">Assigned Customer</th>
                      <th className="py-2 pr-4">Role</th>
                      <th className="py-2 pr-4">Effective Permissions</th>
                      <th className="py-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {ownerCustomerAssignments.map((a) => (
                      <tr key={a.id}>
                        <td className="py-2.5 pr-4 font-medium text-white">{a.username}</td>
                        <td className="py-2.5 pr-4 text-sky-300">
                          {a.customer_name} ({a.customer_code})
                        </td>
                        <td className="py-2.5 pr-4">
                          <span className="rounded bg-slate-800 px-2 py-0.5 text-xs">{a.role_name}</span>
                        </td>
                        <td className="py-2.5 pr-4 text-xs text-slate-400">
                          {a.effective_permissions.length} permissions
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            onClick={() =>
                              void runAction(
                                () =>
                                  api(`/greenrich/customer-assignments/${a.id}`, {
                                    method: 'DELETE',
                                  }),
                                'Removed customer assignment'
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

        {tab === 'customers' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Customer Organizations */}
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
                <h2 className="font-semibold text-white flex items-center gap-2">
                  <Building2 className="h-5 w-5 text-sky-400" /> Customers ({customers.length})
                </h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runAction(async () => {
                      await api('/customers', { method: 'POST', body: JSON.stringify(newCustomer) });
                      setNewCustomer({ code: '', name: '', contact_email: '', contact_phone: '' });
                    }, 'Customer created');
                  }}
                  className="grid grid-cols-2 gap-2"
                >
                  <input
                    placeholder="Customer Code (e.g. SIAM-01)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newCustomer.code}
                    onChange={(e) => setNewCustomer({ ...newCustomer, code: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Customer Name"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newCustomer.name}
                    onChange={(e) => setNewCustomer({ ...newCustomer, name: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Contact Email"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newCustomer.contact_email}
                    onChange={(e) => setNewCustomer({ ...newCustomer, contact_email: e.target.value })}
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-sky-600 hover:bg-sky-500 px-3 py-1.5 text-sm font-medium"
                  >
                    + Add Customer
                  </button>
                </form>

                <div className="divide-y divide-slate-800 max-h-48 overflow-y-auto">
                  {customers.map((c) => (
                    <div key={c.id} className="py-2 flex items-center justify-between text-sm">
                      <div>
                        <span className="font-medium text-white">{c.name}</span>{' '}
                        <span className="text-xs font-mono text-sky-400">{c.code}</span>
                      </div>
                      <button
                        onClick={() =>
                          void runAction(
                            () => api(`/customers/${c.id}`, { method: 'DELETE' }),
                            `Deleted ${c.name}`
                          )
                        }
                        className="text-slate-500 hover:text-rose-400"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>
              </section>

              {/* Customer Users */}
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
                <h2 className="font-semibold text-white flex items-center gap-2">
                  <Users className="h-5 w-5 text-sky-400" /> Customer Users ({customerUsers.length})
                </h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runAction(async () => {
                      await api('/users', {
                        method: 'POST',
                        body: JSON.stringify({ ...newCustUser, user_type: 'customer' }),
                      });
                      setNewCustUser({
                        customer_id: newCustUser.customer_id,
                        username: '',
                        email: '',
                        full_name: '',
                        job_title: '',
                        password: '',
                      });
                    }, 'Customer user created');
                  }}
                  className="grid grid-cols-2 gap-2"
                >
                  <select
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm col-span-2"
                    value={newCustUser.customer_id}
                    onChange={(e) => setNewCustUser({ ...newCustUser, customer_id: e.target.value })}
                    required
                  >
                    <option value="">Select Customer Organization...</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.code})
                      </option>
                    ))}
                  </select>
                  <input
                    placeholder="Username"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newCustUser.username}
                    onChange={(e) => setNewCustUser({ ...newCustUser, username: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Email"
                    type="email"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newCustUser.email}
                    onChange={(e) => setNewCustUser({ ...newCustUser, email: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Full Name"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newCustUser.full_name}
                    onChange={(e) => setNewCustUser({ ...newCustUser, full_name: e.target.value })}
                  />
                  <input
                    placeholder="Password (min 8 chars)"
                    type="password"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newCustUser.password}
                    onChange={(e) => setNewCustUser({ ...newCustUser, password: e.target.value })}
                    required
                  />
                  <button
                    type="submit"
                    className="col-span-2 rounded-lg bg-sky-600 hover:bg-sky-500 px-3 py-1.5 text-sm font-medium"
                  >
                    + Add Customer User
                  </button>
                </form>

                <div className="divide-y divide-slate-800 max-h-40 overflow-y-auto">
                  {customerUsers.map((u) => (
                    <div key={u.id} className="py-2 flex items-center justify-between text-sm">
                      <div>
                        <span className="font-medium text-white">{u.username}</span>{' '}
                        <span className="text-xs text-sky-400">[{u.customer_name}]</span>
                      </div>
                      <button
                        onClick={() =>
                          void runAction(
                            () => api(`/users/${u.id}`, { method: 'DELETE' }),
                            `Deleted ${u.username}`
                          )
                        }
                        className="text-slate-500 hover:text-rose-400"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>
              </section>
            </div>

            {/* Projects & Per-Project RBAC */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
                <h2 className="font-semibold text-white flex items-center gap-2">
                  <FolderKanban className="h-5 w-5 text-sky-400" /> Customer Projects ({projects.length})
                </h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runAction(async () => {
                      const created = await api<Project>('/projects', {
                        method: 'POST',
                        body: JSON.stringify(newProject),
                      });
                      setSelectedProjectId(created.id);
                      setNewProject({
                        customer_id: newProject.customer_id,
                        code: '',
                        site_key: '',
                        name: '',
                        location: '',
                        system_codes: ['solar_pump'],
                      });
                    }, 'Project created');
                  }}
                  className="grid grid-cols-2 gap-2"
                >
                  <select
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm col-span-2"
                    value={newProject.customer_id}
                    onChange={(e) => setNewProject({ ...newProject, customer_id: e.target.value })}
                    required
                  >
                    <option value="">Select Customer...</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                  <input
                    placeholder="Project Code (e.g. PRJ-N1)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                    value={newProject.code}
                    onChange={(e) => setNewProject({ ...newProject, code: e.target.value })}
                    required
                  />
                  <input
                    placeholder="Site Key (e.g. site_north)"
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
                    className="col-span-2 rounded-lg bg-sky-600 hover:bg-sky-500 px-3 py-1.5 text-sm font-medium"
                  >
                    + Create Project
                  </button>
                </form>

                <div className="space-y-2 max-h-56 overflow-y-auto">
                  {projects.map((p) => (
                    <div
                      key={p.id}
                      onClick={() => setSelectedProjectId(p.id)}
                      className={`cursor-pointer rounded-lg border p-3 transition ${
                        selectedProjectId === p.id
                          ? 'border-sky-500 bg-sky-500/10'
                          : 'border-slate-800 bg-slate-950 hover:border-slate-700'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-white">{p.name}</span>
                        <span className="text-xs font-mono text-sky-400">{p.code}</span>
                      </div>
                      <div className="text-xs text-slate-400 mt-1">
                        {p.customer_name} • site_key: <span className="font-mono">{p.site_key}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              {/* Per-Project RBAC Memberships */}
              <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
                <h2 className="font-semibold text-white">
                  Per-Project RBAC {selectedProject ? `— ${selectedProject.name}` : ''}
                </h2>
                {selectedProject ? (
                  <>
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        void runAction(async () => {
                          await api(`/projects/${selectedProject.id}/members`, {
                            method: 'POST',
                            body: JSON.stringify(newProjMember),
                          });
                        }, 'Project RBAC member assigned');
                      }}
                      className="grid grid-cols-1 sm:grid-cols-3 gap-2"
                    >
                      <select
                        className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                        value={newProjMember.user_id}
                        onChange={(e) =>
                          setNewProjMember({ ...newProjMember, user_id: e.target.value })
                        }
                        required
                      >
                        <option value="">Select User...</option>
                        {[
                          ...customerUsers.filter((u) => u.customer_id === selectedProject.customer_id),
                          ...ownerUsers,
                        ].map((u) => (
                          <option key={u.id} value={u.id}>
                            {u.username} ({u.user_type})
                          </option>
                        ))}
                      </select>
                      <select
                        className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                        value={newProjMember.role_id}
                        onChange={(e) =>
                          setNewProjMember({ ...newProjMember, role_id: e.target.value })
                        }
                        required
                      >
                        <option value="">Select Project Role...</option>
                        {projectRoles.map((r) => (
                          <option key={r.id} value={r.id}>
                            {r.name}
                          </option>
                        ))}
                      </select>
                      <button
                        type="submit"
                        className="rounded-lg bg-sky-600 hover:bg-sky-500 px-3 py-1.5 text-sm font-medium"
                      >
                        Assign Project Role
                      </button>
                    </form>

                    <div className="divide-y divide-slate-800 max-h-64 overflow-y-auto">
                      {projectMembers.map((m) => (
                        <div key={m.id} className="py-2.5 flex items-center justify-between text-sm">
                          <div>
                            <span className="font-medium text-white">{m.username}</span>{' '}
                            <span className="rounded bg-sky-500/20 px-2 py-0.5 text-xs text-sky-300">
                              {m.role_name}
                            </span>
                            <div className="text-xs text-slate-400 mt-0.5">
                              {m.effective_permissions.length} effective permissions
                            </div>
                          </div>
                          <button
                            onClick={() =>
                              void runAction(
                                () =>
                                  api(`/projects/${selectedProject.id}/members/${m.id}`, {
                                    method: 'DELETE',
                                  }),
                                'Removed project member'
                              )
                            }
                            className="text-slate-500 hover:text-rose-400"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      ))}
                      {projectMembers.length === 0 && (
                        <p className="text-sm text-slate-500 py-4">
                          No RBAC members assigned to this project yet.
                        </p>
                      )}
                    </div>
                  </>
                ) : (
                  <p className="text-sm text-slate-400">Select or create a project to manage its RBAC.</p>
                )}
              </section>
            </div>
          </div>
        )}

        {tab === 'simulator' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
              <h2 className="font-semibold text-white">Effective Access Simulator</h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void (async () => {
                    const res = await api<AccessCheckResult>('/access/check', {
                      method: 'POST',
                      body: JSON.stringify({
                        user_id: simUserId,
                        permission: simPerm,
                        system_code: simTargetType === 'system' ? simSystemCode : null,
                        project_id: simTargetType === 'project' ? simProjectId : null,
                      }),
                    });
                    setSimResult(res);
                  })();
                }}
                className="space-y-3"
              >
                <select
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={simUserId}
                  onChange={(e) => setSimUserId(e.target.value)}
                  required
                >
                  <option value="">Select User...</option>
                  {[...ownerUsers, ...customerUsers].map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.username} ({u.user_type})
                    </option>
                  ))}
                </select>
                <div className="grid grid-cols-2 gap-2">
                  <select
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                    value={simTargetType}
                    onChange={(e) => setSimTargetType(e.target.value as 'system' | 'project')}
                  >
                    <option value="system">GreenRich System</option>
                    <option value="project">Customer Project</option>
                  </select>
                  {simTargetType === 'system' ? (
                    <select
                      className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                      value={simSystemCode}
                      onChange={(e) => setSimSystemCode(e.target.value)}
                    >
                      {systems.map((s) => (
                        <option key={s.id} value={s.code}>
                          {s.code}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <select
                      className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                      value={simProjectId}
                      onChange={(e) => setSimProjectId(e.target.value)}
                    >
                      {projects.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({p.code})
                        </option>
                      ))}
                    </select>
                  )}
                </div>
                <select
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={simPerm}
                  onChange={(e) => setSimPerm(e.target.value)}
                >
                  {permissions.map((p) => (
                    <option key={p.id} value={p.code}>
                      {p.code}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="w-full rounded-lg bg-violet-600 hover:bg-violet-500 py-2 text-sm font-medium"
                >
                  Check Effective Access
                </button>
              </form>

              {simResult && (
                <div
                  className={`rounded-lg border p-3 text-sm ${
                    simResult.allowed
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                      : 'border-rose-500/40 bg-rose-500/10 text-rose-200'
                  }`}
                >
                  <div className="flex items-center gap-2 font-semibold">
                    {simResult.allowed ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <XCircle className="h-4 w-4 text-rose-400" />
                    )}
                    {simResult.allowed ? 'ALLOWED' : 'DENIED'} — {simResult.reason}
                  </div>
                </div>
              )}
            </section>

            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
              <h2 className="font-semibold text-white">RBAC Audit Log</h2>
              <div className="divide-y divide-slate-800 max-h-80 overflow-y-auto text-xs">
                {audits.map((a) => (
                  <div key={a.id} className="py-2">
                    <span className="font-semibold text-white">{a.actor_username}</span>{' '}
                    <span className="text-violet-300">{a.action}</span>{' '}
                    <span className="text-slate-400">
                      ({a.target_type}: {a.target_id})
                    </span>
                  </div>
                ))}
              </div>
            </section>

            {/* Owner Customer RBAC Assignments */}
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
              <h2 className="font-semibold text-white">
                Owner Customer RBAC Assignments (Assign GreenRich Staff to Take Care of Customers)
              </h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void runAction(async () => {
                    await api('/greenrich/customer-assignments', {
                      method: 'POST',
                      body: JSON.stringify(newOwnerCustAssign),
                    });
                  }, 'Owner customer RBAC assigned');
                }}
                className="grid grid-cols-1 md:grid-cols-4 gap-3"
              >
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newOwnerCustAssign.user_id}
                  onChange={(e) =>
                    setNewOwnerCustAssign({ ...newOwnerCustAssign, user_id: e.target.value })
                  }
                  required
                >
                  <option value="">Select GreenRich User...</option>
                  {ownerUsers.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.username} ({u.full_name || u.job_title})
                    </option>
                  ))}
                </select>
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newOwnerCustAssign.customer_id}
                  onChange={(e) =>
                    setNewOwnerCustAssign({ ...newOwnerCustAssign, customer_id: e.target.value })
                  }
                  required
                >
                  <option value="">Select Customer...</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code})
                    </option>
                  ))}
                </select>
                <select
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
                  value={newOwnerCustAssign.role_id}
                  onChange={(e) =>
                    setNewOwnerCustAssign({ ...newOwnerCustAssign, role_id: e.target.value })
                  }
                  required
                >
                  <option value="">Select Owner Role...</option>
                  {ownerRoles.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2 text-sm font-medium"
                >
                  Assign Customer
                </button>
              </form>

              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2 pr-4">GreenRich User</th>
                      <th className="py-2 pr-4">Assigned Customer</th>
                      <th className="py-2 pr-4">Role</th>
                      <th className="py-2 pr-4">Effective Permissions</th>
                      <th className="py-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {ownerCustomerAssignments.map((a) => (
                      <tr key={a.id}>
                        <td className="py-2.5 pr-4 font-medium text-white">{a.username}</td>
                        <td className="py-2.5 pr-4 text-sky-300">
                          {a.customer_name} ({a.customer_code})
                        </td>
                        <td className="py-2.5 pr-4">
                          <span className="rounded bg-slate-800 px-2 py-0.5 text-xs">{a.role_name}</span>
                        </td>
                        <td className="py-2.5 pr-4 text-xs text-slate-400">
                          {a.effective_permissions.length} permissions
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            onClick={() =>
                              void runAction(
                                () =>
                                  api(`/greenrich/customer-assignments/${a.id}`, {
                                    method: 'DELETE',
                                  }),
                                'Removed customer assignment'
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
      </main>
    </div>
  );
}
