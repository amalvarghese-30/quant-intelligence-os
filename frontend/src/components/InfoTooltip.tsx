import React, { useState } from 'react';
import { Info } from 'lucide-react';

const GLOSSARY: Record<string, string> = {
  IV: 'Implied Volatility: The market’s expectation of how much the underlying price may move, derived from option premiums.',
  Delta: 'How much an option’s price changes for a 1-unit move in the underlying asset.',
  Gamma: 'How fast Delta changes as the underlying price moves.',
  Theta: 'Daily time decay: how much value an option loses each day as expiry approaches.',
  Vega: 'How much an option’s price changes for a 1% change in Implied Volatility.',
  'Open Interest': 'Total number of active, unclosed futures or options contracts.',
  Contango: 'Later-month futures cost more than the near month. Rolling a long position costs money (negative roll yield).',
  Backwardation: 'Near-month futures cost more than later months, signaling tight supply and positive roll yield for longs.',
  'Sharpe Ratio': 'Risk-adjusted return: excess return divided by volatility. Above 1.0 is generally solid.',
  Drawdown: 'Peak-to-trough percentage decline in portfolio equity before a new peak is reached.',
  Margin: 'Collateral locked to hold a leveraged futures or short options position.',
  Basis: 'Price difference between the spot asset and its futures contract.',
};

export const InfoTooltip: React.FC<{ term: keyof typeof GLOSSARY | string }> = ({ term }) => {
  const [open, setOpen] = useState(false);
  const text = GLOSSARY[term] || 'Quantitative financial metric.';
  return (
    <span className="relative inline-flex items-center ml-1">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        className="text-slate-400 hover:text-sky-500 focus:outline-none"
        aria-label={`Explain ${term}`}
      >
        <Info className="w-3.5 h-3.5" />
      </button>
      {open && (
        <span className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 z-50 w-60 rounded-lg bg-slate-900 dark:bg-slate-800 text-slate-100 text-xs p-2.5 shadow-xl border border-slate-700 pointer-events-none">
          <span className="font-semibold text-sky-400 block mb-0.5">{term}</span>
          {text}
        </span>
      )}
    </span>
  );
};
