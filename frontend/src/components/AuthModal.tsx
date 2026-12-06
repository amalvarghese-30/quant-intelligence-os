import React, { useState } from 'react';
import { apiFetch, setToken } from '../lib/api';

interface AuthModalProps {
  onSuccess: (user: any) => void;
  onClose?: () => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({ onSuccess, onClose }) => {
  const [mode, setMode] = useState<'login' | 'register'>('register');
  const [email, setEmail] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [currency, setCurrency] = useState<'INR' | 'USD'>('INR');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'register') {
        const res = await apiFetch('/auth/register', {
          method: 'POST',
          body: JSON.stringify({ email, username, password, preferred_currency: currency }),
        });
        setToken(res.access_token);
        onSuccess(res.user);
      } else {
        const res = await apiFetch('/auth/login', {
          method: 'POST',
          body: JSON.stringify({ username_or_email: username || email, password }),
        });
        setToken(res.access_token);
        onSuccess(res.user);
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-2xl">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-bold">Quant Intelligence OS</h2>
            <p className="text-xs text-slate-500">Paper Trading — Virtual Money Workstation</p>
          </div>
          {onClose && (
            <button onClick={onClose} className="text-xs text-slate-400 hover:text-slate-200">
              Close
            </button>
          )}
        </div>

        <div className="flex gap-2 mb-4 bg-slate-100 dark:bg-slate-800 p-1 rounded-lg">
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`flex-1 py-1.5 text-xs font-semibold rounded-md ${mode === 'register' ? 'bg-sky-600 text-white' : 'text-slate-500'}`}
          >
            Create Account (₹1,00,000 Virtual)
          </button>
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`flex-1 py-1.5 text-xs font-semibold rounded-md ${mode === 'login' ? 'bg-sky-600 text-white' : 'text-slate-500'}`}
          >
            Sign In
          </button>
        </div>

        <form onSubmit={submit} className="space-y-3">
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-medium mb-1">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="trader@example.com"
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm"
              />
            </div>
          )}
          <div>
            <label className="block text-xs font-medium mb-1">
              {mode === 'register' ? 'Username' : 'Username or Email'}
            </label>
            <input
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="quant_trader"
              className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••"
              className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm"
            />
          </div>
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-medium mb-1">Default Virtual Currency</label>
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value as 'INR' | 'USD')}
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm"
              >
                <option value="INR">INR (₹1,00,000 Virtual Capital)</option>
                <option value="USD">USD ($100,000 Virtual Capital)</option>
              </select>
            </div>
          )}

          {error && <p className="text-xs text-rose-500 bg-rose-500/10 p-2 rounded-lg">{error}</p>}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-sm font-semibold disabled:opacity-50"
          >
            {loading ? 'Please wait...' : mode === 'register' ? 'Create Virtual Account & Enter' : 'Sign In'}
          </button>
        </form>
      </div>
    </div>
  );
};
