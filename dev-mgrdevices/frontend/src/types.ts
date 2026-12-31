export interface Me {
  username: string;
  is_superuser: boolean;
  user_type: string;
}

export interface Project {
  id: string;
  code: string;
  site_key: string;
  name: string;
  site_type: string;
  capacity_kw: number;
  province: string;
  device_count: number;
}

export interface DeviceType {
  id: string;
  code: string;
  name: string;
  category: string;
  description: string;
}

export interface Device {
  id: string;
  site_id: string;
  site_key: string;
  site_name: string;
  device_type_id: string;
  device_type_code: string;
  device_type_name: string;
  category: string;
  device_key: string;
  name: string;
  mqtt_topic: string;
  serial_number: string;
  firmware: string;
  is_enabled: boolean;
  status: string;
  last_seen_at: string | null;
}

export interface DiscoveredDevice {
  mqtt_topic: string;
  suggested_site_key: string;
  suggested_device_key: string;
  existing_site_id: string | null;
  existing_site_name: string | null;
  host: string | null;
  message_count: number;
  last_seen_at: string;
  suggested_type_code: string;
  sample_pv_power: number | null;
  sample_inverter_temp: number | null;
}
