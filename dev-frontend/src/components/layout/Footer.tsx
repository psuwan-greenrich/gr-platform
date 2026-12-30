import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';

type InfoModalType = 'docs' | 'support' | 'privacy' | null;

function getUtcPlus7String(): string {
  const now = new Date();
  const utcMs = now.getTime() + now.getTimezoneOffset() * 60000;
  const bkk = new Date(utcMs + 7 * 3600000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${bkk.getFullYear()}-${pad(bkk.getMonth() + 1)}-${pad(bkk.getDate())} ${pad(
    bkk.getHours()
  )}:${pad(bkk.getMinutes())}:${pad(bkk.getSeconds())} (UTC+7)`;
}

export const Footer: React.FC = () => {
  const { wsConnected, t } = usePlatform();
  const [serverTime, setServerTime] = useState<string>(() => getUtcPlus7String());
  const [modal, setModal] = useState<InfoModalType>(null);

  useEffect(() => {
    const id = setInterval(() => {
      setServerTime(getUtcPlus7String());
    }, 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <>
      <footer className="h-[36px] shrink-0 px-4 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-[11px] text-slate-500 dark:text-slate-400 flex items-center justify-between gap-4 z-30">
        {/* Left: Company Info */}
        <div className="truncate">
          {t.footer.copyright}
        </div>

        {/* Center: Platform Metadata + WebSocket + Server Time */}
        <div className="hidden lg:flex items-center gap-3 shrink-0">
          <span className="font-medium text-slate-700 dark:text-slate-300">
            GreenRich IIoT Platform v2.4.0
          </span>
          <span className="text-slate-300 dark:text-slate-700">|</span>
          <span className="inline-flex items-center gap-1.5">
            <span className="relative flex h-2 w-2">
              {wsConnected && (
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
              )}
              <span
                className={`relative inline-flex rounded-full h-2 w-2 ${
                  wsConnected ? 'bg-emerald-500' : 'bg-rose-500'
                }`}
              />
            </span>
            <span className={wsConnected ? 'text-emerald-600 dark:text-emerald-400 font-medium' : 'text-rose-500'}>
              {wsConnected ? t.footer.wsConnected : t.footer.wsDisconnected}
            </span>
          </span>
          <span className="text-slate-300 dark:text-slate-700">|</span>
          <span className="font-mono text-[10px]">{serverTime}</span>
        </div>

        {/* Right: Quick Links */}
        <div className="flex items-center gap-3 shrink-0">
          <button
            onClick={() => setModal('docs')}
            className="hover:text-emerald-500 transition-colors"
          >
            {t.footer.documentation}
          </button>
          <button
            onClick={() => setModal('support')}
            className="hover:text-emerald-500 transition-colors"
          >
            {t.footer.support}
          </button>
          <button
            onClick={() => setModal('privacy')}
            className="hover:text-emerald-500 transition-colors"
          >
            {t.footer.privacyPolicy}
          </button>
        </div>
      </footer>

      {modal && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={() => setModal(null)}
        >
          <div
            className="w-full max-w-md rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                {modal === 'docs' && t.footer.docsTitle}
                {modal === 'support' && t.footer.supportTitle}
                {modal === 'privacy' && t.footer.privacyTitle}
              </h3>
              <button
                onClick={() => setModal(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="pt-3 text-xs leading-relaxed text-slate-600 dark:text-slate-300 space-y-2">
              {modal === 'docs' && (
                <>
                  <p>
                    Use the 6-level geographical drill-down on the Map Explorer to navigate from{' '}
                    <strong>Country → Region → Province → District → Sub-district → Project Site</strong>.
                  </p>
                  <p>
                    At the Project Site level, hover over any IIoT device pin to inspect live telemetry or click{' '}
                    <strong>View Full Device Telemetry →</strong> for historical charts and diagnostics.
                  </p>
                </>
              )}
              {modal === 'support' && (
                <>
                  <p>NOC Engineering Desk: <span className="font-mono text-emerald-500">noc@greenrich-iiot.co.th</span></p>
                  <p>24/7 Industrial Field Hotline: <span className="font-mono">+66 2 019 8800</span></p>
                  <p>MQTT Broker Endpoint: <span className="font-mono">wss://broker.greenrich-iiot.co.th:8883</span></p>
                </>
              )}
              {modal === 'privacy' && (
                <>
                  <p>
                    All industrial sensor telemetry, inverter metrics, and site coordinates are encrypted in transit via TLS 1.3 and retained in accordance with Thailand PDPA &amp; ISO/IEC 27001 standards.
                  </p>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
};
