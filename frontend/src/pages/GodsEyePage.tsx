import React, { useEffect, useState } from 'react';
import { Radar, RefreshCw, AlertTriangle, ExternalLink } from 'lucide-react';
import { apiFetch } from '../lib/api';

export const GodsEyePage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiFetch('/autopilot/gods-eye');
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  // Equirectangular projection helper for 800x400 SVG map
  const project = (lat: number, lon: number) => ({
    x: ((lon + 180) / 360) * 800,
    y: ((90 - lat) / 180) * 400,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Radar className="w-6 h-6 text-emerald-400" /> God&apos;s Eye — Global Situational Awareness
          </h1>
          <p className="text-xs text-slate-400">
            Supplementary OSINT layer: Maritime chokepoints, energy hubs, GDACS disasters, Open-Meteo weather anomalies & GDELT geopolitical events.
          </p>
        </div>
        <button
          onClick={load}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh OSINT
        </button>
      </div>

      {/* Tactical SVG World Map */}
      <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 space-y-3">
        <div className="text-[10px] font-bold uppercase tracking-wider text-amber-400">
          {data?.label || 'LOADING GLOBAL OSINT LAYER...'}
        </div>

        <div className="w-full overflow-hidden rounded-lg bg-slate-950 border border-slate-800">
          <svg viewBox="0 0 800 400" className="w-full h-auto">
            {/* Grid lines */}
            {[-60, -30, 0, 30, 60].map((lat) => {
              const y = ((90 - lat) / 180) * 400;
              return <line key={lat} x1={0} y1={y} x2={800} y2={y} stroke="#1e293b" strokeDasharray="3 3" />;
            })}
            {[-120, -60, 0, 60, 120].map((lon) => {
              const x = ((lon + 180) / 360) * 800;
              return <line key={lon} x1={x} y1={0} x2={x} y2={400} stroke="#1e293b" strokeDasharray="3 3" />;
            })}
            <line x1={0} y1={200} x2={800} y2={200} stroke="#334155" strokeWidth={0.8} />

            {/* Strategic Nodes */}
            {(data?.nodes || []).map((n: any) => {
              const { x, y } = project(n.lat, n.lon);
              const color = n.risk_level === 'HIGH' ? '#f43f5e' : n.risk_level === 'ELEVATED' ? '#f59e0b' : '#10b981';
              return (
                <g key={n.id}>
                  <circle cx={x} cy={y} r={14} fill={color} fillOpacity={0.18} />
                  <circle cx={x} cy={y} r={5} fill={color} stroke="#0f172a" strokeWidth={1.5} />
                  <text x={x + 9} y={y + 3} fill="#cbd5e1" fontSize="10" fontWeight="600">
                    {n.name}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      </div>

      {/* Node Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {(data?.nodes || []).map((n: any) => (
          <div key={n.id} className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-bold">{n.name}</span>
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                n.risk_level === 'HIGH' ? 'bg-rose-500/20 text-rose-400' :
                n.risk_level === 'ELEVATED' ? 'bg-amber-500/20 text-amber-400' :
                'bg-emerald-500/20 text-emerald-400'
              }`}>
                {n.risk_level} ({n.risk_score})
              </span>
            </div>
            <div className="text-[11px] text-slate-400">{n.category} • {n.region}</div>
            {n.weather && (
              <div className="text-xs font-mono text-slate-300">
                Weather: {n.weather.temp_c}°C • Wind {n.weather.wind_kmh} km/h • Precip {n.weather.precip_mm} mm
              </div>
            )}
            <div className="text-[11px] text-sky-400">
              Impacts: {n.affected_symbols.join(', ')}
            </div>
            {n.matched_events?.length > 0 && (
              <div className="pt-1 border-t border-slate-800 text-[11px] text-slate-400">
                OSINT Hits: {n.matched_events.length} recent GDELT articles
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Live GDELT & GDACS Feeds */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
          <h2 className="text-sm font-bold">GDELT Geopolitical & Supply-Chain Events</h2>
          {(data?.gdelt_events || []).map((ev: any, i: number) => (
            <a key={i} href={ev.url} target="_blank" rel="noreferrer" className="block p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/50 hover:bg-slate-800 text-xs">
              <div className="font-medium flex items-center justify-between gap-2">
                <span className="truncate">{ev.title}</span>
                <ExternalLink className="w-3 h-3 shrink-0 text-slate-400" />
              </div>
              <div className="text-[10px] text-slate-500 mt-0.5">{ev.source} • Sentiment: {ev.sentiment}</div>
            </a>
          ))}
        </div>

        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-500" /> GDACS Global Disaster Alerts
          </h2>
          {(data?.disasters || []).map((d: any, i: number) => (
            <a key={i} href={d.link} target="_blank" rel="noreferrer" className="block p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/50 hover:bg-slate-800 text-xs">
              <div className="font-medium">{d.title}</div>
              <div className="text-[10px] text-slate-500 mt-0.5">{d.published}</div>
            </a>
          ))}
        </div>
      </div>
    </div>
  );
};
