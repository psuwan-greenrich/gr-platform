#!/usr/bin/env node
import { createHmac, randomUUID } from 'node:crypto';

const args = process.argv.slice(2);
const getArg = (flag, fallback) => {
  const idx = args.indexOf(flag);
  return idx !== -1 && args[idx + 1] ? args[idx + 1] : fallback;
};
const hasFlag = (flag) => args.includes(flag);

const preset = getArg('--preset', 'intrusion');
const baseUrl = getArg('--url', process.env.NOTIFY_URL || 'http://localhost:4200');
const apiKey = getArg('--api-key', process.env.NOTIFY_API_KEY || 'dev-notify-secret-key');
const hmacSecret = getArg('--hmac-secret', process.env.NOTIFY_HMAC_SECRET || 'dev-notify-hmac-secret');
const useHmac = hasFlag('--hmac');

const now = new Date().toISOString();

const PRESETS = {
  intrusion: {
    event_id: `evt-intr-${randomUUID().slice(0, 8)}`,
    source: 'perimeter-ai-nvr',
    category: 'intrusion',
    event_type: 'intrusion.detected',
    severity: 'critical',
    timestamp: now,
    device_id: 'CAM-GATE-01',
    message: 'Unauthorized person detected inside Zone A perimeter',
    metadata: { zone: 'North Gate', confidence: 0.94 },
  },
  solar: {
    event_id: `evt-solar-${randomUUID().slice(0, 8)}`,
    source: 'solartech-plc',
    category: 'power',
    event_type: 'power.solar_failed',
    severity: 'critical',
    timestamp: now,
    device_id: 'INV-001',
    message: 'Solar DC bus voltage dropped below 120V during daylight',
    metadata: { pv_voltage: 98.4, pv_power_kw: 0 },
  },
  mains: {
    event_id: `evt-mains-${randomUUID().slice(0, 8)}`,
    source: 'ats-controller',
    category: 'power',
    event_type: 'power.mains_failed',
    severity: 'critical',
    timestamp: now,
    device_id: 'ATS-MAIN-01',
    message: 'Mains grid utility power lost; switched to backup battery',
    metadata: { ac_input_voltage: 0, battery_soc_pct: 86 },
  },
  camera: {
    event_id: `evt-cam-${randomUUID().slice(0, 8)}`,
    source: 'mediamtx-watchdog',
    category: 'camera',
    event_type: 'camera.lost',
    severity: 'warning',
    timestamp: now,
    device_id: 'CAM-02',
    message: 'RTSP stream heartbeat timeout after 30s',
    metadata: { rtsp_url: 'rtsp://157.85.102.185:8554/cam2' },
  },
  recover: {
    event_id: `evt-rec-${randomUUID().slice(0, 8)}`,
    source: 'mediamtx-watchdog',
    category: 'camera',
    event_type: 'camera.recovered',
    severity: 'info',
    timestamp: now,
    device_id: 'CAM-02',
    message: 'RTSP stream restored and receiving frames',
    metadata: { rtsp_url: 'rtsp://157.85.102.185:8554/cam2' },
  },
};

const payload = PRESETS[preset];
if (!payload) {
  console.error(`Unknown preset "${preset}". Use: ${Object.keys(PRESETS).join(', ')}`);
  process.exit(1);
}

const rawBody = JSON.stringify(payload);
const headers = { 'Content-Type': 'application/json' };
if (useHmac) {
  const sig = createHmac('sha256', hmacSecret).update(rawBody).digest('hex');
  headers['X-Signature-256'] = `sha256=${sig}`;
} else {
  headers['X-API-Key'] = apiKey;
}

const res = await fetch(`${baseUrl}/api/v1/alerts`, {
  method: 'POST',
  headers,
  body: rawBody,
});

const data = await res.json();
console.log(`Status: ${res.status}`, data);
if (!res.ok) process.exit(1);
