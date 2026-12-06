import React, { useEffect, useState } from 'react';
import { CloudRain, AlertTriangle } from 'lucide-react';
import { apiFetch } from '../lib/api';

export const ClimatePage: React.FC = () => {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiFetch('/intelligence/climate').then(setData).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <CloudRain className="w-6 h-6 text-cyan-500" /> Commodities & Climate Intelligence
        </h1>
        <p className="text-sm text-slate-500">
          Commodity hub weather monitoring (Open-Meteo non-commercial) and GDACS global disaster alerts.
        </p>
      </div>

      {data?.license_note && (
        <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs text-amber-400">
          License Compliance: {data.license_note} (Enabled: {String(data.open_meteo_enabled)})
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {(data?.hubs || []).map((h: any) => (
          <div key={h.name} className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
            <div className="text-xs font-semibold text-cyan-400">{h.commodity}</div>
            <div className="text-sm font-bold">{h.name}</div>
            <div className="grid grid-cols-3 gap-2 pt-2 text-xs">
              <div className="p-2 rounded bg-slate-50 dark:bg-slate-800/60">
                <div className="text-slate-500">Temp</div>
                <div className="font-mono font-bold">{h.temperature_c}°C</div>
              </div>
              <div className="p-2 rounded bg-slate-50 dark:bg-slate-800/60">
                <div className="text-slate-500">Precip</div>
                <div className="font-mono font-bold">{h.precipitation_mm} mm</div>
              </div>
              <div className="p-2 rounded bg-slate-50 dark:bg-slate-800/60">
                <div className="text-slate-500">Wind</div>
                <div className="font-mono font-bold">{h.wind_speed_kmh} km/h</div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <h2 className="text-base font-bold flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-amber-500" /> GDACS Global Disaster & Infrastructure Alerts
        </h2>
        <div className="space-y-2">
          {(data?.disaster_alerts || []).map((d: any, i: number) => (
            <a
              key={i}
              href={d.link}
              target="_blank"
              rel="noreferrer"
              className="block p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs"
            >
              <div className="font-semibold">{d.title}</div>
              <div className="text-slate-500 mt-0.5">{d.published} • {d.source}</div>
            </a>
          ))}
        </div>
      </div>
    </div>
  );
};
