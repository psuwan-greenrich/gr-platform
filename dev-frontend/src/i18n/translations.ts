export type Language = 'en' | 'th';

export interface Translations {
  brandSubtitle: string;
  nav: {
    platformModules: string;
    mapExplorer: string;
    deviceManagement: string;
    analyticsReports: string;
    alertsLogs: string;
    systemSettings: string;
    mapViewModes: string;
    standardMap: string;
    satelliteHybrid: string;
    terrain: string;
    floorplan3d: string;
    siteHierarchyTree: string;
    thailandAllSites: string;
  };
  header: {
    backZoomOut: string;
    mapExplorer: string;
    liveStream: string;
    switchToLight: string;
    switchToDark: string;
    switchLanguage: string;
  };
  kpi: {
    totalProjects: string;
    nationwideFleet: string;
    scopePrefix: string;
    onlineDevices: string;
    operationalSuffix: string;
    activeAlerts: string;
    requiresAttention: string;
    allNominal: string;
    totalPowerYield: string;
    realtimeOutput: string;
  };
  footer: {
    copyright: string;
    wsConnected: string;
    wsDisconnected: string;
    documentation: string;
    support: string;
    privacyPolicy: string;
    docsTitle: string;
    supportTitle: string;
    privacyTitle: string;
  };
  map: {
    fallbackTitle: string;
    fallbackDescPrefix: string;
    fallbackDescSuffix: string;
    addKey: string;
    enterFloorplan: string;
    openFloorplanHint: string;
    clickClusterHint: string;
    levelLabel: string;
    switchToSatellite: string;
    iiotNodes: string;
    online: string;
    warning: string;
    critical: string;
    viewFullTelemetry: string;
  };
  devices: {
    title: string;
    subtitlePrefix: string;
    subtitleSuffix: string;
    searchPlaceholder: string;
    colDevice: string;
    colProjectSite: string;
    colStatus: string;
    colTelemetry: string;
    colIpFirmware: string;
    colAction: string;
    telemetryBtn: string;
    emptyState: string;
    allDevices: string;
    locateOnFloorplan: string;
    pingDevice: string;
    diagnosticSync: string;
    exportDeviceLog: string;
    category: string;
    serialNumber: string;
    firmwareVersion: string;
    edgeIpAddress: string;
    lastTelemetry: string;
    recentLogs: string;
    noDeviceLogs: string;
  };
  reports: {
    title: string;
    subtitle: string;
    exportBtn: string;
    totalInstalledCapacity: string;
    acrossSitesPrefix: string;
    acrossSitesSuffix: string;
    liveFleetOutput: string;
    loadFactorSuffix: string;
    co2Avoided: string;
    emissionFactor: string;
    chartTitle: string;
    modalTitle: string;
    downloadCsv: string;
    rawSiteMetrics: string;
    printPdf: string;
    executiveSummary: string;
  };
  alerts: {
    title: string;
    unackPrefix: string;
    unackSuffix: string;
    acknowledgeAll: string;
    inspect: string;
    acknowledge: string;
    acknowledged: string;
    deviceLabel: string;
    metricLabel: string;
    limitLabel: string;
  };
  settings: {
    title: string;
    subtitle: string;
    languageTitle: string;
    languageDesc: string;
    apiKeyTitle: string;
    apiKeyDesc: string;
    saveApiKey: string;
    clear: string;
    savedNotice: string;
    thresholdTitle: string;
    warnLabel: string;
    critLabel: string;
    enabled: string;
    disabled: string;
  };
}

export const TRANSLATIONS: Record<Language, Translations> = {
  en: {
    brandSubtitle: 'Eco-Tech Telemetry',
    nav: {
      platformModules: 'Platform Modules',
      mapExplorer: 'Map Explorer',
      deviceManagement: 'Device Management',
      analyticsReports: 'Analytics & Reports',
      alertsLogs: 'Alerts & Logs',
      systemSettings: 'System Settings',
      mapViewModes: 'Map View Modes',
      standardMap: 'Standard Map',
      satelliteHybrid: 'Satellite / Hybrid',
      terrain: 'Terrain',
      floorplan3d: 'Project Floorplan / 3D',
      siteHierarchyTree: 'Site Hierarchy Tree',
      thailandAllSites: 'Thailand (All Sites)',
    },
    header: {
      backZoomOut: 'Back / Zoom Out',
      mapExplorer: 'Map Explorer',
      liveStream: 'Live Stream',
      switchToLight: 'Switch to Light Mode',
      switchToDark: 'Switch to Dark Mode',
      switchLanguage: 'Switch Language (TH / EN)',
    },
    kpi: {
      totalProjects: 'Total Projects',
      nationwideFleet: 'Nationwide Fleet',
      scopePrefix: 'Scope:',
      onlineDevices: 'Online Devices',
      operationalSuffix: '% Operational',
      activeAlerts: 'Active Alerts',
      requiresAttention: 'Requires Attention',
      allNominal: 'All Systems Nominal',
      totalPowerYield: 'Total Power / Yield',
      realtimeOutput: 'Real-time Active Output',
    },
    footer: {
      copyright: '© 2026 GreenRich Energy & IIoT Solutions Co., Ltd. All rights reserved.',
      wsConnected: 'WebSocket: Connected',
      wsDisconnected: 'WebSocket: Disconnected',
      documentation: 'Documentation',
      support: 'Support',
      privacyPolicy: 'Privacy Policy',
      docsTitle: 'Platform Documentation',
      supportTitle: 'GreenRich IIoT Support',
      privacyTitle: 'Privacy & Telemetry Data Policy',
    },
    map: {
      fallbackTitle: 'Interactive Thailand Fallback Map Active',
      fallbackDescPrefix: 'Set',
      fallbackDescSuffix: 'or configure in Settings.',
      addKey: 'Add Key',
      enterFloorplan: 'Enter Project Floorplan / 3D View',
      openFloorplanHint: 'Click to open Floorplan / 3D View',
      clickClusterHint: 'Click any cluster to drill down',
      levelLabel: 'Level:',
      switchToSatellite: 'Switch to Satellite Map',
      iiotNodes: 'IIoT Nodes',
      online: 'Online',
      warning: 'Warning',
      critical: 'Critical',
      viewFullTelemetry: 'View Full Device Telemetry',
    },
    devices: {
      title: 'IIoT Device Management',
      subtitlePrefix: 'Real-time health, firmware inventory, and live telemetry across',
      subtitleSuffix: 'edge nodes.',
      searchPlaceholder: 'Search device ID, name, site...',
      colDevice: 'Device',
      colProjectSite: 'Project Site',
      colStatus: 'Status',
      colTelemetry: 'Primary Telemetry',
      colIpFirmware: 'IP / Firmware',
      colAction: 'Action',
      telemetryBtn: 'Telemetry',
      emptyState: 'No IIoT devices match your filter criteria.',
      allDevices: 'All Devices',
      locateOnFloorplan: 'Locate on Floorplan',
      pingDevice: 'Ping Device',
      diagnosticSync: 'Diagnostic Sync',
      exportDeviceLog: 'Export Device Log',
      category: 'Category',
      serialNumber: 'Serial Number',
      firmwareVersion: 'Firmware Version',
      edgeIpAddress: 'Edge IP Address',
      lastTelemetry: 'Last Telemetry',
      recentLogs: 'Recent Status & Threshold Logs',
      noDeviceLogs: 'No threshold breaches recorded for this device. All parameters nominal.',
    },
    reports: {
      title: 'Analytics & Energy Reports',
      subtitle: 'Fleet-wide generation, capacity utilization, and carbon offset telemetry.',
      exportBtn: 'Export CSV / PDF Report',
      totalInstalledCapacity: 'Total Installed Capacity',
      acrossSitesPrefix: 'Across',
      acrossSitesSuffix: 'Thailand IIoT Sites',
      liveFleetOutput: 'Live Fleet Active Output',
      loadFactorSuffix: '% instantaneous load factor',
      co2Avoided: 'Estimated Daily CO₂ Avoided',
      emissionFactor: 'Grid emission factor: 0.48 kgCO₂/kWh',
      chartTitle: 'Installed Capacity vs. Live Active Output by Project (kW)',
      modalTitle: 'Export Telemetry Report',
      downloadCsv: 'Download CSV',
      rawSiteMetrics: 'Raw Site Metrics',
      printPdf: 'Print / Save PDF',
      executiveSummary: 'Executive Summary',
    },
    alerts: {
      title: 'Alerts & Threshold Breach Logs',
      unackPrefix: '',
      unackSuffix: 'unacknowledged alert(s) requiring operator review.',
      acknowledgeAll: 'Acknowledge All',
      inspect: 'Inspect',
      acknowledge: 'Acknowledge',
      acknowledged: 'Acknowledged',
      deviceLabel: 'Device:',
      metricLabel: 'Metric:',
      limitLabel: 'Limit:',
    },
    settings: {
      title: 'System Settings & Threshold Rules',
      subtitle: 'Configure language, Google Maps JavaScript API credentials, and automated IIoT alert thresholds.',
      languageTitle: 'Interface Language (ภาษา / Language)',
      languageDesc: 'Switch the platform interface between English and Thai.',
      apiKeyTitle: 'Google Maps JavaScript API Key',
      apiKeyDesc:
        'Provide your Google Maps API key below for instant browser testing (stored in localStorage), or set VITE_GOOGLE_MAPS_API_KEY in your .env file.',
      saveApiKey: 'Save API Key',
      clear: 'Clear',
      savedNotice: 'Google Maps API key updated. Return to Map Explorer to view.',
      thresholdTitle: 'Telemetry Alert Threshold Rules',
      warnLabel: 'Warn:',
      critLabel: 'Crit:',
      enabled: 'ENABLED',
      disabled: 'DISABLED',
    },
  },
  th: {
    brandSubtitle: 'ระบบโทรมาตรอุตสาหกรรม',
    nav: {
      platformModules: 'โมดูลแพลตฟอร์ม',
      mapExplorer: 'แผนที่สำรวจโครงการ',
      deviceManagement: 'จัดการอุปกรณ์ IIoT',
      analyticsReports: 'วิเคราะห์และรายงาน',
      alertsLogs: 'การแจ้งเตือนและบันทึก',
      systemSettings: 'ตั้งค่าระบบ',
      mapViewModes: 'โหมดมุมมองแผนที่',
      standardMap: 'แผนที่มาตรฐาน',
      satelliteHybrid: 'ดาวเทียม / ไฮบริด',
      terrain: 'ภูมิประเทศ',
      floorplan3d: 'ผังโรงงาน / 3 มิติ',
      siteHierarchyTree: 'โครงสร้างพื้นที่โครงการ',
      thailandAllSites: 'ประเทศไทย (ทุกโครงการ)',
    },
    header: {
      backZoomOut: 'ย้อนกลับ / ซูมออก',
      mapExplorer: 'แผนที่สำรวจ',
      liveStream: 'ข้อมูลสด',
      switchToLight: 'สลับเป็นโหมดสว่าง',
      switchToDark: 'สลับเป็นโหมดมืด',
      switchLanguage: 'เปลี่ยนภาษา (ไทย / อังกฤษ)',
    },
    kpi: {
      totalProjects: 'โครงการทั้งหมด',
      nationwideFleet: 'เครือข่ายทั่วประเทศ',
      scopePrefix: 'ขอบเขต:',
      onlineDevices: 'อุปกรณ์ออนไลน์',
      operationalSuffix: '% พร้อมใช้งาน',
      activeAlerts: 'แจ้งเตือนที่ทำงานอยู่',
      requiresAttention: 'ต้องตรวจสอบ',
      allNominal: 'ระบบทำงานปกติ',
      totalPowerYield: 'กำลังผลิตไฟฟ้ารวม',
      realtimeOutput: 'กำลังไฟฟ้าจริงปัจจุบัน',
    },
    footer: {
      copyright: '© 2026 บริษัท กรีนริช เอ็นเนอร์ยี่ แอนด์ ไอไอโอที โซลูชั่นส์ จำกัด สงวนลิขสิทธิ์',
      wsConnected: 'WebSocket: เชื่อมต่อแล้ว',
      wsDisconnected: 'WebSocket: ขาดการเชื่อมต่อ',
      documentation: 'คู่มือใช้งาน',
      support: 'ศูนย์ช่วยเหลือ',
      privacyPolicy: 'นโยบายความเป็นส่วนตัว',
      docsTitle: 'คู่มือการใช้งานแพลตฟอร์ม',
      supportTitle: 'ศูนย์ช่วยเหลือ GreenRich IIoT',
      privacyTitle: 'นโยบายความเป็นส่วนตัวและข้อมูลโทรมาตร',
    },
    map: {
      fallbackTitle: 'กำลังใช้งานแผนที่ประเทศไทยสำรอง',
      fallbackDescPrefix: 'ตั้งค่า',
      fallbackDescSuffix: 'หรือกรอกคีย์ในหน้าตั้งค่าระบบ',
      addKey: 'ใส่คีย์',
      enterFloorplan: 'เข้าสู่มุมมองผังโครงการ / 3 มิติ',
      openFloorplanHint: 'คลิกเพื่อเปิดผังโครงการ / 3 มิติ',
      clickClusterHint: 'คลิกกลุ่มจุดเพื่อเจาะลึกระดับพื้นที่',
      levelLabel: 'ระดับ:',
      switchToSatellite: 'สลับเป็นแผนที่ดาวเทียม',
      iiotNodes: 'โหนด IIoT',
      online: 'ออนไลน์',
      warning: 'เฝ้าระวัง',
      critical: 'วิกฤต',
      viewFullTelemetry: 'ดูข้อมูลโทรมาตรเต็มรูปแบบ',
    },
    devices: {
      title: 'การจัดการอุปกรณ์ IIoT',
      subtitlePrefix: 'สถานะสุขภาพ เวอร์ชันเฟิร์มแวร์ และข้อมูลโทรมาตรสดจาก',
      subtitleSuffix: 'อุปกรณ์ปลายทาง',
      searchPlaceholder: 'ค้นหารหัส ชื่ออุปกรณ์ หรือโครงการ...',
      colDevice: 'อุปกรณ์',
      colProjectSite: 'สถานที่ / โครงการ',
      colStatus: 'สถานะ',
      colTelemetry: 'ค่าโทรมาตรหลัก',
      colIpFirmware: 'IP / เฟิร์มแวร์',
      colAction: 'จัดการ',
      telemetryBtn: 'ดูข้อมูล',
      emptyState: 'ไม่พบอุปกรณ์ IIoT ที่ตรงกับเงื่อนไขการค้นหา',
      allDevices: 'อุปกรณ์ทั้งหมด',
      locateOnFloorplan: 'ดูตำแหน่งบนผัง',
      pingDevice: 'ทดสอบ Ping',
      diagnosticSync: 'ซิงค์วินิจฉัย',
      exportDeviceLog: 'ส่งออกบันทึกอุปกรณ์',
      category: 'หมวดหมู่',
      serialNumber: 'หมายเลขซีเรียล',
      firmwareVersion: 'เวอร์ชันเฟิร์มแวร์',
      edgeIpAddress: 'ที่อยู่ IP ปลายทาง',
      lastTelemetry: 'อัปเดตล่าสุด',
      recentLogs: 'ประวัติสถานะและการแจ้งเตือนล่าสุด',
      noDeviceLogs: 'ไม่พบการละเมิดเกณฑ์แจ้งเตือนสำหรับอุปกรณ์นี้ ค่าทั้งหมดปกติ',
    },
    reports: {
      title: 'การวิเคราะห์และรายงานพลังงาน',
      subtitle: 'ภาพรวมการผลิตไฟฟ้า การใช้กำลังติดตั้ง และปริมาณคาร์บอนที่ลดได้',
      exportBtn: 'ส่งออกรายงาน CSV / PDF',
      totalInstalledCapacity: 'กำลังการผลิตติดตั้งรวม',
      acrossSitesPrefix: 'ครอบคลุม',
      acrossSitesSuffix: 'โครงการในประเทศไทย',
      liveFleetOutput: 'กำลังผลิตสดรวมทุกโครงการ',
      loadFactorSuffix: '% อัตราการใช้งานกำลังผลิตขณะนี้',
      co2Avoided: 'ปริมาณ CO₂ ที่ลดได้ต่อวัน (โดยประมาณ)',
      emissionFactor: 'ค่าแฟกเตอร์สายส่ง: 0.48 kgCO₂/kWh',
      chartTitle: 'เปรียบเทียบกำลังติดตั้งกับกำลังผลิตสดรายโครงการ (kW)',
      modalTitle: 'ส่งออกรายงานข้อมูลโทรมาตร',
      downloadCsv: 'ดาวน์โหลด CSV',
      rawSiteMetrics: 'ข้อมูลดิบรายโครงการ',
      printPdf: 'พิมพ์ / บันทึก PDF',
      executiveSummary: 'สรุปสำหรับผู้บริหาร',
    },
    alerts: {
      title: 'ประวัติการแจ้งเตือนและเกินเกณฑ์',
      unackPrefix: 'มีรายการแจ้งเตือนที่รอรับทราบ',
      unackSuffix: 'รายการ',
      acknowledgeAll: 'รับทราบทั้งหมด',
      inspect: 'ตรวจสอบ',
      acknowledge: 'รับทราบ',
      acknowledged: 'รับทราบแล้ว',
      deviceLabel: 'อุปกรณ์:',
      metricLabel: 'ตัวชี้วัด:',
      limitLabel: 'เกณฑ์:',
    },
    settings: {
      title: 'ตั้งค่าระบบและเกณฑ์การแจ้งเตือน',
      subtitle: 'กำหนดค่าภาษา คีย์ Google Maps JavaScript API และเกณฑ์แจ้งเตือน IIoT อัตโนมัติ',
      languageTitle: 'ภาษาของระบบ (Language / ภาษา)',
      languageDesc: 'สลับภาษาแสดงผลของแพลตฟอร์มระหว่างภาษาไทยและภาษาอังกฤษ',
      apiKeyTitle: 'คีย์ Google Maps JavaScript API',
      apiKeyDesc:
        'ระบุ Google Maps API Key ด้านล่างเพื่อทดสอบทันทีบนเบราว์เซอร์ (บันทึกใน localStorage) หรือกำหนด VITE_GOOGLE_MAPS_API_KEY ในไฟล์ .env',
      saveApiKey: 'บันทึก API Key',
      clear: 'ล้างค่า',
      savedNotice: 'บันทึก Google Maps API Key แล้ว กลับไปที่แผนที่สำรวจเพื่อดูผลลัพธ์',
      thresholdTitle: 'กฎเกณฑ์การแจ้งเตือนค่าโทรมาตร',
      warnLabel: 'เตือน:',
      critLabel: 'วิกฤต:',
      enabled: 'เปิดใช้งาน',
      disabled: 'ปิดใช้งาน',
    },
  },
};
