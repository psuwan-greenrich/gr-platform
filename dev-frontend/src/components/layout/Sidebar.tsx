import React, { useMemo, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Building2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Globe2,
  Layers,
  Map as MapIcon,
  Mountain,
  Satellite,
  Settings,
  Zap,
} from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';
import type { MapViewMode } from '../../types/iiot';

export const Sidebar: React.FC = () => {
  const {
    sidebarCollapsed,
    toggleSidebar,
    projects,
    selection,
    setSelection,
    mapViewMode,
    setMapViewMode,
    alerts,
    t,
  } = usePlatform();

  const location = useLocation();
  const navigate = useNavigate();
  const [treeExpanded, setTreeExpanded] = useState(true);

  const unackAlertsCount = useMemo(
    () => alerts.filter((a) => !a.acknowledged).length,
    [alerts]
  );

  // Build unique hierarchy tree from projects
  const hierarchy = useMemo(() => {
    const regions = new Map<
      string,
      Map<string, Map<string, Map<string, typeof projects>>>
    >();
    for (const p of projects) {
      if (!regions.has(p.region)) regions.set(p.region, new Map());
      const provMap = regions.get(p.region)!;
      if (!provMap.has(p.province)) provMap.set(p.province, new Map());
      const distMap = provMap.get(p.province)!;
      if (!distMap.has(p.district)) distMap.set(p.district, new Map());
      const subMap = distMap.get(p.district)!;
      if (!subMap.has(p.subdistrict)) subMap.set(p.subdistrict, []);
      subMap.get(p.subdistrict)!.push(p);
    }
    return regions;
  }, [projects]);

  const handleModeSwitch = (mode: MapViewMode) => {
    setMapViewMode(mode);
    if (mode === 'floorplan' && !selection.projectId && projects.length > 0) {
      const first = projects[0];
      setSelection({
        country: first.country,
        region: first.region,
        province: first.province,
        district: first.district,
        subdistrict: first.subdistrict,
        projectId: first.id,
      });
    } else if (mode !== 'floorplan' && selection.projectId) {
      // Keep project selected if user wants satellite view of project, or stay on map
    }
    if (location.pathname !== '/') {
      navigate('/');
    }
  };

  const navItems = [
    { to: '/', label: t.nav.mapExplorer, icon: MapIcon, exact: true },
    { to: '/devices', label: t.nav.deviceManagement, icon: Cpu },
    { to: '/reports', label: t.nav.analyticsReports, icon: BarChart3 },
    {
      to: '/alerts',
      label: t.nav.alertsLogs,
      icon: AlertTriangle,
      badge: unackAlertsCount > 0 ? unackAlertsCount : undefined,
    },
    { to: '/settings', label: t.nav.systemSettings, icon: Settings },
  ];

  const viewModes: { id: MapViewMode; label: string; icon: React.FC<{ className?: string }> }[] = [
    { id: 'standard', label: t.nav.standardMap, icon: MapIcon },
    { id: 'satellite', label: t.nav.satelliteHybrid, icon: Satellite },
    { id: 'terrain', label: t.nav.terrain, icon: Mountain },
    { id: 'floorplan', label: t.nav.floorplan3d, icon: Building2 },
  ];

  return (
    <aside
      style={{ width: sidebarCollapsed ? 72 : 260 }}
      className="relative flex flex-col shrink-0 h-full border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/95 transition-all duration-300 ease-in-out select-none z-30"
    >
      {/* Brand Header */}
      <div className="h-14 flex items-center justify-between px-4 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="w-9 h-9 rounded-xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center shrink-0">
            <Zap className="w-5 h-5 text-emerald-500" />
          </div>
          {!sidebarCollapsed && (
            <div className="leading-tight truncate">
              <div className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
                GreenRich <span className="text-emerald-500">IIoT</span>
              </div>
              <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                {t.brandSubtitle}
              </div>
            </div>
          )}
        </div>

        <button
          onClick={toggleSidebar}
          title={sidebarCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
          className="w-7 h-7 rounded-lg flex items-center justify-center text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors shrink-0"
        >
          {sidebarCollapsed ? (
            <ChevronRight className="w-4 h-4" />
          ) : (
            <ChevronLeft className="w-4 h-4" />
          )}
        </button>
      </div>

      {/* Scrollable Navigation Content */}
      <div className="flex-1 overflow-y-auto py-3 px-2.5 space-y-5">
        {/* Primary Navigation */}
        <div className="space-y-1">
          {!sidebarCollapsed && (
            <div className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
              {t.nav.platformModules}
            </div>
          )}
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.exact}
                title={sidebarCollapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-2.5 py-2 rounded-lg text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-emerald-500/12 text-emerald-600 dark:text-emerald-400 border border-emerald-500/25 shadow-xs'
                      : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/70 border border-transparent'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!sidebarCollapsed && <span className="truncate flex-1">{item.label}</span>}
                {!sidebarCollapsed && item.badge !== undefined && (
                  <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-rose-500/15 text-rose-500 border border-rose-500/30">
                    {item.badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </div>

        {/* Map View Modes */}
        <div className="space-y-1">
          {!sidebarCollapsed ? (
            <div className="px-2.5 pb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
              <Layers className="w-3 h-3" />
              <span>{t.nav.mapViewModes}</span>
            </div>
          ) : (
            <div className="border-t border-slate-200 dark:border-slate-800 my-2" />
          )}

          {viewModes.map((mode) => {
            const Icon = mode.icon;
            const active = mapViewMode === mode.id && location.pathname === '/';
            return (
              <button
                key={mode.id}
                onClick={() => handleModeSwitch(mode.id)}
                title={sidebarCollapsed ? mode.label : undefined}
                className={`w-full flex items-center gap-3 px-2.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-slate-800 dark:text-emerald-400 border border-slate-700'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60 border border-transparent'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!sidebarCollapsed && <span className="truncate">{mode.label}</span>}
              </button>
            );
          })}
        </div>

        {/* Hierarchy Quick-Jump Tree (Only when expanded) */}
        {!sidebarCollapsed && (
          <div className="space-y-1.5">
            <button
              onClick={() => setTreeExpanded((v) => !v)}
              className="w-full px-2.5 py-1 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500 hover:text-slate-600 dark:hover:text-slate-300"
            >
              <span className="flex items-center gap-1.5">
                <Globe2 className="w-3 h-3" />
                {t.nav.siteHierarchyTree}
              </span>
              {treeExpanded ? (
                <ChevronDown className="w-3 h-3" />
              ) : (
                <ChevronRight className="w-3 h-3" />
              )}
            </button>

            {treeExpanded && (
              <div className="pl-1.5 space-y-1 text-xs">
                <button
                  onClick={() => {
                    setSelection({ country: 'Thailand' });
                    if (location.pathname !== '/') navigate('/');
                  }}
                  className={`w-full text-left px-2 py-1 rounded-md font-medium flex items-center gap-1.5 transition-colors ${
                    !selection.region
                      ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                      : 'text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/60'
                  }`}
                >
                  <Activity className="w-3 h-3 text-emerald-500 shrink-0" />
                  <span>{t.nav.thailandAllSites}</span>
                </button>

                <div className="pl-2 border-l border-slate-200 dark:border-slate-800 space-y-1">
                  {Array.from(hierarchy.entries()).map(([region, provMap]) => {
                    const isRegionActive = selection.region === region;
                    return (
                      <div key={region} className="space-y-0.5">
                        <button
                          onClick={() => {
                            setSelection({ country: 'Thailand', region });
                            if (location.pathname !== '/') navigate('/');
                          }}
                          className={`w-full text-left px-2 py-1 rounded-md truncate transition-colors ${
                            isRegionActive && !selection.province
                              ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-semibold'
                              : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/50'
                          }`}
                        >
                          {region}
                        </button>

                        {/* Show provinces/projects under region */}
                        <div className="pl-2.5 border-l border-slate-200 dark:border-slate-800 space-y-0.5">
                          {Array.from(provMap.entries()).map(([province, distMap]) => (
                            <div key={province} className="space-y-0.5">
                              <button
                                onClick={() => {
                                  setSelection({ country: 'Thailand', region, province });
                                  if (location.pathname !== '/') navigate('/');
                                }}
                                className={`w-full text-left px-2 py-0.5 rounded text-[11px] truncate transition-colors ${
                                  selection.province === province && !selection.district
                                    ? 'text-emerald-600 dark:text-emerald-400 font-semibold'
                                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
                                }`}
                              >
                                {province}
                              </button>

                              {Array.from(distMap.entries()).map(([district, subMap]) =>
                                Array.from(subMap.entries()).map(([subdistrict, siteList]) =>
                                  siteList.map((site) => {
                                    const activeSite = selection.projectId === site.id;
                                    const dotColor =
                                      site.status === 'CRITICAL'
                                        ? 'bg-rose-500'
                                        : site.status === 'WARNING'
                                        ? 'bg-amber-500'
                                        : 'bg-emerald-500';
                                    return (
                                      <button
                                        key={site.id}
                                        onClick={() => {
                                          setSelection({
                                            country: 'Thailand',
                                            region,
                                            province,
                                            district,
                                            subdistrict,
                                            projectId: site.id,
                                          });
                                          if (location.pathname !== '/') navigate('/');
                                        }}
                                        className={`w-full text-left pl-3 pr-1.5 py-1 rounded text-[11px] flex items-center gap-1.5 transition-colors ${
                                          activeSite
                                            ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 font-medium'
                                            : 'text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/50'
                                        }`}
                                      >
                                        <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotColor}`} />
                                        <span className="truncate">{site.name}</span>
                                      </button>
                                    );
                                  })
                                )
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  );
};
