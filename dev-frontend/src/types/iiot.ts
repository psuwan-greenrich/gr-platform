export type DrillLevel =
  | 'COUNTRY'
  | 'REGION'
  | 'PROVINCE'
  | 'DISTRICT'
  | 'SUBDISTRICT'
  | 'PROJECT_SITE';

export type MapViewMode = 'standard' | 'satellite' | 'terrain' | 'floorplan';

export type DeviceStatus = 'ONLINE' | 'WARNING' | 'CRITICAL' | 'OFFLINE';

export type DeviceCategory =
  | 'INVERTER'
  | 'WEATHER_STATION'
  | 'ENERGY_METER'
  | 'WATER_METER'
  | 'IOT_GATEWAY'
  | 'BATTERY_ESS'
  | 'CAMERA';

export interface TelemetryMetric {
  key: string;
  label: string;
  value: number;
  unit: string;
  min: number;
  max: number;
  history: number[];
  thresholdWarn?: number;
  thresholdCrit?: number;
}

export interface IIoTDevice {
  id: string;
  name: string;
  category: DeviceCategory;
  projectId: string;
  status: DeviceStatus;
  xPercent: number;
  yPercent: number;
  firmware: string;
  serialNumber: string;
  ipAddress: string;
  zone: string;
  lastUpdated: string;
  rtspUrl?: string;
  metrics: TelemetryMetric[];
}

export interface ProjectSite {
  id: string;
  name: string;
  code: string;
  type: 'SOLAR_FARM' | 'SMART_FACTORY' | 'MICROGRID' | 'AGRO_PV';
  capacityKw: number;
  country: string;
  region: string;
  province: string;
  district: string;
  subdistrict: string;
  lat: number;
  lng: number;
  status: DeviceStatus;
  blueprintTheme: 'solar' | 'factory' | 'microgrid' | 'agro';
  devices: IIoTDevice[];
}

export interface DrillSelection {
  country: string;
  region?: string;
  province?: string;
  district?: string;
  subdistrict?: string;
  projectId?: string;
}

export interface GeoClusterNode {
  id: string;
  label: string;
  level: DrillLevel;
  lat: number;
  lng: number;
  projectCount: number;
  onlineDevices: number;
  totalDevices: number;
  activeAlerts: number;
  totalPowerKw: number;
  status: DeviceStatus;
  selection: DrillSelection;
}

export interface AlertLog {
  id: string;
  timestamp: string;
  deviceId: string;
  deviceName: string;
  projectId: string;
  projectName: string;
  severity: 'WARNING' | 'CRITICAL' | 'INFO';
  metric: string;
  value: string;
  threshold: string;
  message: string;
  acknowledged: boolean;
}

export interface ThresholdRule {
  id: string;
  metricKey: string;
  label: string;
  unit: string;
  warnValue: number;
  critValue: number;
  enabled: boolean;
}
