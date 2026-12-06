import React, { useEffect, useState } from 'react';
import { Globe, Bot, Newspaper, ExternalLink } from 'lucide-react';
import { apiFetch } from '../lib/api';

export const ResearchNewsPage: React.FC = () => {
  const [macro, setMacro] = useState<any[]>([]);
  const [news, setNews] = useState<any[]>([]);
  const [query, setQuery] = useState('crude oil OR federal reserve OR RBI');
  const [ollama, setOllama] = useState<any>(null);

  // AI Research
  const [aiSymbol, setAiSymbol] = useState('WTI');
  const [aiQuestion, setAiQuestion] = useState('Analyze the current technical regime, risks, and recent news.');
  const [aiReport, setAiReport] = useState<any>(null);
  const [aiLoading, setAiLoading] = useState(false);

  useEffect(() => {
    apiFetch('/intelligence/macro').then((r) => setMacro(r.indicators || [])).catch(() => {});
    apiFetch('/intelligence/ollama-status').then(setOllama).catch(() => {});
    loadNews();
  }, []);

  const loadNews = async () => {
    const r = await apiFetch(`/intelligence/news?query=${encodeURIComponent(query)}&limit=15`).catch(() => ({ articles: [] }));
    setNews(r.articles || []);
  };

  const runAi = async () => {
    setAiLoading(true);
    try {
      const r = await apiFetch('/intelligence/ai-research', {
        method: 'POST',
        body: JSON.stringify({ symbol: aiSymbol, question: aiQuestion }),
      });
      setAiReport(r);
    } finally {
      setAiLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Globe className="w-6 h-6 text-sky-500" /> Global Macro, News & Local AI Research
        </h1>
        <p className="text-sm text-slate-500">
          FRED & World Bank macro series, GDELT & Regulatory RSS news with sentiment, and local Ollama evidence synthesis.
        </p>
      </div>

      {/* AI Quantitative Research Assistant */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold flex items-center gap-2">
            <Bot className="w-4 h-4 text-purple-400" /> AI Quantitative Research Assistant (Local Ollama)
          </h2>
          <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${ollama?.online ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-500/15 text-slate-400'}`}>
            {ollama?.online ? `Ollama Online (${ollama.configured_model})` : 'Ollama Offline (Deterministic Evidence Mode)'}
          </span>
        </div>

        <div className="flex flex-wrap gap-2">
          <select value={aiSymbol} onChange={(e) => setAiSymbol(e.target.value)} className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
            <option value="WTI">WTI</option>
            <option value="BRENT">BRENT</option>
            <option value="MCX_CRUDEOIL">MCX_CRUDEOIL</option>
            <option value="NIFTY50">NIFTY50</option>
            <option value="RELIANCE.NS">RELIANCE.NS</option>
            <option value="GOLD">GOLD</option>
          </select>
          <input
            type="text"
            value={aiQuestion}
            onChange={(e) => setAiQuestion(e.target.value)}
            className="flex-1 min-w-[240px] px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
          />
          <button onClick={runAi} disabled={aiLoading} className="px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white text-xs font-semibold">
            {aiLoading ? 'Analyzing...' : 'Generate Evidence Report'}
          </button>
        </div>

        {aiReport && (
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-700 space-y-2 text-xs">
            <div className="text-[10px] font-bold text-amber-400 uppercase">{aiReport.label}</div>
            <div className="whitespace-pre-wrap text-slate-200 leading-relaxed">{aiReport.conclusion}</div>
            <div className="pt-2 border-t border-slate-700 text-slate-400">
              <strong>Risk Manager:</strong> {aiReport.risks_and_uncertainty}
            </div>
          </div>
        )}
      </div>

      {/* Macro Indicators */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <h2 className="text-base font-bold">Global Macroeconomic Indicators (FRED & World Bank)</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {macro.map((m) => (
            <div key={m.id} className="p-3.5 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
              <div className="text-[11px] text-slate-400">{m.category} • {m.source}</div>
              <div className="text-xs font-semibold mt-0.5">{m.name}</div>
              <div className="text-xl font-bold font-mono mt-1">{m.latest_value} <span className="text-xs font-normal text-slate-400">{m.unit}</span></div>
              <div className="text-[11px] text-slate-500 mt-1">
                Prev: {m.previous_value} • Date: {m.latest_date}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* News & Sentiment */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold flex items-center gap-2">
            <Newspaper className="w-4 h-4 text-sky-500" /> News & Event Intelligence (GDELT & Official RSS)
          </h2>
          <div className="flex gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
            />
            <button onClick={loadNews} className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-semibold">
              Search
            </button>
          </div>
        </div>
        <div className="space-y-2">
          {news.map((n, i) => (
            <div key={i} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
              <div className="space-y-1 max-w-3xl">
                <a href={n.url} target="_blank" rel="noreferrer" className="text-sm font-medium hover:text-sky-400 inline-flex items-center gap-1">
                  {n.title} <ExternalLink className="w-3 h-3 shrink-0" />
                </a>
                <div className="text-[11px] text-slate-500 flex flex-wrap gap-2">
                  <span>{n.source}</span>
                  <span>• {n.provider}</span>
                  {n.affected_instruments?.length > 0 && (
                    <span className="text-sky-400">• Related: {n.affected_instruments.join(', ')}</span>
                  )}
                </div>
              </div>
              <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                n.sentiment === 'Positive' ? 'bg-emerald-500/15 text-emerald-400' :
                n.sentiment === 'Negative' ? 'bg-rose-500/15 text-rose-400' :
                'bg-slate-500/15 text-slate-400'
              }`}>
                {n.sentiment} ({Math.round((n.confidence || 0.5) * 100)}%)
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
