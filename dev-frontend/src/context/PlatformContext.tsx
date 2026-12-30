import React, { createContext, useContext, useEffect, useState } from 'react';
import {
  INITIAL_ALERTS,
  INITIAL_THRESHOLD_RULES,
  getCurrentDrillLevel,
} from '../data/mockIIoTData';
import { useRealtimeTelemetry, type DataSourceMode } from '../hooks/useRealtimeTelemetry';
import { TRANSLATIONS, type Language, type Translations } from '../i18n/translations';
import type {
  AlertLog,
  DrillLevel,
  DrillSelection,
  IIoTDevice,
  MapViewMode,
  ProjectSite,
  ThresholdRule,
} from '../types/iiot';

interface PlatformContextValue {
  theme: 'dark' | 'light';
  toggleTheme: () => void;
  language: Language;
  setLanguage: (lang: Language) => void;
  toggleLanguage: () => void;
  t: Translations;
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;
  googleMapsApiKey: string;
  setGoogleMapsApiKey: (key: string) => void;
  selection: DrillSelection;
  drillLevel: DrillLevel;
  setSelection: (sel: DrillSelection) => void;
  drillBack: () => void;
  resetToCountry: () => void;
  mapViewMode: MapViewMode;
  setMapViewMode: (mode: MapViewMode) => void;
  projects: ProjectSite[];
  lastTick: string;
  wsConnected: boolean;
  dataSource: DataSourceMode;
  setDataSource: (mode: DataSourceMode) => void;
  pgError: string | null;
  pgRowCount: number;
  refreshTelemetry: () => Promise<void>;
  findDeviceById: (deviceId: string) => { device: IIoTDevice; project: ProjectSite } | null;
  alerts: AlertLog[];
  acknowledgeAlert: (id: string) => void;
  acknowledgeAllAlerts: () => void;
  thresholdRules: ThresholdRule[];
  updateThresholdRule: (rule: ThresholdRule) => void;
}

const PlatformContext = createContext<PlatformContextValue | null>(null);

const STORAGE_THEME_KEY = 'greenrich_theme';
const STORAGE_SIDEBAR_KEY = 'greenrich_sidebar_collapsed';
const STORAGE_GMAPS_KEY = 'greenrich_gmaps_api_key';
const STORAGE_LANG_KEY = 'greenrich_lang';
const STORAGE_DATA_SOURCE_KEY = 'greenrich_data_source';

export const PlatformProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    const saved = localStorage.getItem(STORAGE_THEME_KEY);
    return saved === 'light' ? 'light' : 'dark';
  });

  const [language, setLanguageState] = useState<Language>(() => {
    const saved = localStorage.getItem(STORAGE_LANG_KEY);
    return saved === 'th' ? 'th' : 'en';
  });

  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    return localStorage.getItem(STORAGE_SIDEBAR_KEY) === 'true';
  });

  const [googleMapsApiKey, setGoogleMapsApiKeyState] = useState<string>(() => {
    const envKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY as string | undefined;
    const localKey = localStorage.getItem(STORAGE_GMAPS_KEY);
    return (localKey && localKey.trim()) || (envKey && envKey.trim()) || '';
  });

  const [selection, setSelectionState] = useState<DrillSelection>({ country: 'Thailand' });
  const [mapViewMode, setMapViewMode] = useState<MapViewMode>('standard');
  const [dataSource, setDataSourceState] = useState<DataSourceMode>(() => {
    const saved = localStorage.getItem(STORAGE_DATA_SOURCE_KEY);
    return saved === 'demo' ? 'demo' : 'postgresql';
  });
  const [demoAlerts, setDemoAlerts] = useState<AlertLog[]>(INITIAL_ALERTS);
  const [ackedPgAlertIds, setAckedPgAlertIds] = useState<Set<string>>(() => new Set());
  const [thresholdRules, setThresholdRules] = useState<ThresholdRule[]>(INITIAL_THRESHOLD_RULES);

  const {
    projects,
    pgAlerts,
    lastTick,
    wsConnected,
    pgError,
    pgRowCount,
    refreshNow,
    findDeviceById,
  } = useRealtimeTelemetry(dataSource, 3000);

  const alerts: AlertLog[] =
    dataSource === 'demo'
      ? demoAlerts
      : pgAlerts.map((a) => ({
          ...a,
          acknowledged: ackedPgAlertIds.has(a.id),
        }));

  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    localStorage.setItem(STORAGE_THEME_KEY, theme);
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));

  const toggleSidebar = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem(STORAGE_SIDEBAR_KEY, String(next));
      return next;
    });
  };

  const setGoogleMapsApiKey = (key: string) => {
    const trimmed = key.trim();
    setGoogleMapsApiKeyState(trimmed);
    if (trimmed) {
      localStorage.setItem(STORAGE_GMAPS_KEY, trimmed);
    } else {
      localStorage.removeItem(STORAGE_GMAPS_KEY);
    }
  };

  const setSelection = (sel: DrillSelection) => {
    setSelectionState(sel);
    if (sel.projectId) {
      setMapViewMode('floorplan');
    } else if (mapViewMode === 'floorplan') {
      setMapViewMode('standard');
    }
  };

  const drillLevel = getCurrentDrillLevel(selection);

  const drillBack = () => {
    if (selection.projectId) {
      setSelection({ ...selection, projectId: undefined });
    } else if (selection.subdistrict) {
      setSelection({ ...selection, subdistrict: undefined });
    } else if (selection.district) {
      setSelection({ ...selection, district: undefined });
    } else if (selection.province) {
      setSelection({ ...selection, province: undefined });
    } else if (selection.region) {
      setSelection({ country: selection.country });
    }
  };

  const resetToCountry = () => {
    setSelection({ country: 'Thailand' });
  };

  const acknowledgeAlert = (id: string) => {
    if (dataSource === 'demo') {
      setDemoAlerts((prev) => prev.map((a) => (a.id === id ? { ...a, acknowledged: true } : a)));
    } else {
      setAckedPgAlertIds((prev) => new Set(prev).add(id));
    }
  };

  const acknowledgeAllAlerts = () => {
    if (dataSource === 'demo') {
      setDemoAlerts((prev) => prev.map((a) => ({ ...a, acknowledged: true })));
    } else {
      setAckedPgAlertIds((prev) => {
        const next = new Set(prev);
        for (const a of pgAlerts) next.add(a.id);
        return next;
      });
    }
  };

  const setDataSource = (mode: DataSourceMode) => {
    setDataSourceState(mode);
    localStorage.setItem(STORAGE_DATA_SOURCE_KEY, mode);
    setSelectionState({ country: 'Thailand' });
    setMapViewMode('standard');
  };

  const updateThresholdRule = (updated: ThresholdRule) => {
    setThresholdRules((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
  };

  const setLanguage = (lang: Language) => {
    setLanguageState(lang);
    localStorage.setItem(STORAGE_LANG_KEY, lang);
  };

  const toggleLanguage = () => {
    setLanguage(language === 'en' ? 'th' : 'en');
  };

  return (
    <PlatformContext.Provider
      value={{
        theme,
        toggleTheme,
        language,
        setLanguage,
        toggleLanguage,
        t: TRANSLATIONS[language],
        sidebarCollapsed,
        toggleSidebar,
        googleMapsApiKey,
        setGoogleMapsApiKey,
        selection,
        drillLevel,
        setSelection,
        drillBack,
        resetToCountry,
        mapViewMode,
        setMapViewMode,
        projects,
        lastTick,
        wsConnected,
        dataSource,
        setDataSource,
        pgError,
        pgRowCount,
        refreshTelemetry: refreshNow,
        findDeviceById,
        alerts,
        acknowledgeAlert,
        acknowledgeAllAlerts,
        thresholdRules,
        updateThresholdRule,
      }}
    >
      {children}
    </PlatformContext.Provider>
  );
};

export function usePlatform(): PlatformContextValue {
  const ctx = useContext(PlatformContext);
  if (!ctx) {
    throw new Error('usePlatform must be used within a PlatformProvider');
  }
  return ctx;
}
