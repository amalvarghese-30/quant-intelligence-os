import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  CandlestickChart,
  Flame,
  Calculator,
  FlaskConical,
  Globe,
  CloudRain,
  Wallet,
  Settings,
  Bot,
  Radar,
  Layers,
  Menu,
  X,
  LogIn,
  LogOut,
  Sun,
  Moon,
} from 'lucide-react';
import { apiFetch, getToken, setToken } from './lib/api';
import { AuthModal } from './components/AuthModal';
import { OverviewPage } from './pages/OverviewPage';
import { MarketsPage } from './pages/MarketsPage';
import { CrudeOilPage } from './pages/CrudeOilPage';
import { OptionsPage } from './pages/OptionsPage';
import { StrategyBacktestPage } from './pages/StrategyBacktestPage';
import { ResearchNewsPage } from './pages/ResearchNewsPage';
import { ClimatePage } from './pages/ClimatePage';
import { PaperTradingPage } from './pages/PaperTradingPage';
import { AutopilotPage } from './pages/AutopilotPage';
import { GodsEyePage } from './pages/GodsEyePage';
import { QuantOSPlanPage } from './pages/QuantOSPlanPage';
import { SettingsPage } from './pages/SettingsPage';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'autopilot', label: 'AI Autopilot', icon: Bot },
  { id: 'godseye', label: "God's Eye OSINT", icon: Radar },
  { id: 'quantos', label: 'MCX & Chronos Plan', icon: Layers },
  { id: 'markets', label: 'Markets', icon: CandlestickChart },
  { id: 'crude', label: 'Crude Oil', icon: Flame },
  { id: 'options', label: 'Options', icon: Calculator },
  { id: 'strategy', label: 'Strategy & Backtest', icon: FlaskConical },
  { id: 'research', label: 'Macro, News & AI', icon: Globe },
  { id: 'climate', label: 'Climate & Agri', icon: CloudRain },
  { id: 'paper', label: 'Paper Trading', icon: Wallet },
  { id: 'settings', label: 'Settings', icon: Settings },
];

const VALID_TABS = new Set(NAV_ITEMS.map((n) => n.id));

function getInitialTab(): string {
  const params = new URLSearchParams(window.location.search);
  const qTab = params.get('tab');
  if (qTab && VALID_TABS.has(qTab)) return qTab;
  const path = window.location.pathname.replace(/^\/+|\/+$/g, '').toLowerCase();
  if (path === 'gods-eye' || path === 'godseye') return 'godseye';
  if (VALID_TABS.has(path)) return path;
  return 'overview';
}

export function App() {
  const [activeTab, setActiveTab] = useState(getInitialTab);
  const [selectedSymbol, setSelectedSymbol] = useState('WTI');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [uiMode, setUiMode] = useState<'beginner' | 'advanced'>('beginner');
  const [user, setUser] = useState<any>(null);
  const [showAuth, setShowAuth] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
  }, [theme]);

  useEffect(() => {
    if (getToken()) {
      apiFetch('/auth/me').then(setUser).catch(() => setToken(null));
    }
  }, []);

  const handleSelectInstrument = (sym: string) => {
    setSelectedSymbol(sym);
    setActiveTab('markets');
  };

  const logout = () => {
    setToken(null);
    setUser(null);
  };

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Sidebar */}
      <aside className={`fixed md:static inset-y-0 left-0 z-40 w-64 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex flex-col transition-transform ${mobileMenu ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}`}>
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div>
            <div className="font-extrabold text-base tracking-tight text-sky-500">QUANT OS</div>
            <div className="text-[10px] text-slate-500 uppercase tracking-wider">Research & Paper Trading</div>
          </div>
          <button onClick={() => setMobileMenu(false)} className="md:hidden text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveTab(item.id);
                  setMobileMenu(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-semibold transition ${
                  active
                    ? 'bg-sky-600 text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="px-3 py-1.5 rounded-lg bg-amber-500/15 border border-amber-500/30 text-[10px] font-bold text-amber-400 text-center">
            PAPER MODE — VIRTUAL MONEY
          </div>
          {user ? (
            <div className="flex items-center justify-between px-2 py-1 text-xs">
              <span className="font-semibold truncate">{user.username}</span>
              <button onClick={logout} className="text-slate-400 hover:text-rose-400" title="Sign Out">
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <button
              onClick={() => setShowAuth(true)}
              className="w-full flex items-center justify-center gap-1.5 py-2 rounded-lg bg-slate-800 text-white text-xs font-semibold"
            >
              <LogIn className="w-3.5 h-3.5" /> Sign In / Virtual Account
            </button>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur px-4 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileMenu(true)} className="md:hidden p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800">
              <Menu className="w-5 h-5" />
            </button>
            <span className="text-xs font-semibold text-slate-500 hidden sm:inline">
              Quant Intelligence OS • Zero-Cost Open-Source Workstation
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setUiMode((m) => (m === 'beginner' ? 'advanced' : 'beginner'))}
              className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-[11px] font-semibold uppercase"
            >
              {uiMode}
            </button>
            <button
              onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
              className="p-2 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-500 hover:text-sky-500"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-6 max-w-7xl w-full mx-auto">
          {activeTab === 'overview' && <OverviewPage onSelectInstrument={handleSelectInstrument} onNavigate={setActiveTab} />}
          {activeTab === 'autopilot' && <AutopilotPage user={user} onRequireAuth={() => setShowAuth(true)} />}
          {activeTab === 'godseye' && <GodsEyePage />}
          {activeTab === 'quantos' && <QuantOSPlanPage />}
          {activeTab === 'markets' && <MarketsPage selectedSymbol={selectedSymbol} onSelectSymbol={setSelectedSymbol} />}
          {activeTab === 'crude' && <CrudeOilPage />}
          {activeTab === 'options' && <OptionsPage />}
          {activeTab === 'strategy' && <StrategyBacktestPage />}
          {activeTab === 'research' && <ResearchNewsPage />}
          {activeTab === 'climate' && <ClimatePage />}
          {activeTab === 'paper' && <PaperTradingPage user={user} onRequireAuth={() => setShowAuth(true)} />}
          {activeTab === 'settings' && (
            <SettingsPage
              theme={theme}
              onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
              uiMode={uiMode}
              onToggleUiMode={() => setUiMode((m) => (m === 'beginner' ? 'advanced' : 'beginner'))}
            />
          )}
        </main>
      </div>

      {showAuth && (
        <AuthModal
          onSuccess={(u) => {
            setUser(u);
            setShowAuth(false);
          }}
          onClose={() => setShowAuth(false)}
        />
      )}
    </div>
  );
}

export default App;
