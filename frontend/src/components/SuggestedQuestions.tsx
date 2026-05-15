import React from 'react';
import { Zap } from 'lucide-react';

interface Household {
  id: string;
  name: string;
  aum: number;
  last_meeting_date: string;
  account_types: string[];
}

interface Suggestion {
  label: string;
  query: string;
  tag: 'analysis' | 'risk' | 'meeting' | 'planning';
}

function daysSince(s: string): number {
  if (!s) return 9999;
  return Math.floor((Date.now() - new Date(s + 'T00:00:00').getTime()) / 86400000);
}

function getSuggestions(household: Household | null): Suggestion[] {
  if (!household) {
    return [
      { label: 'Overdue meetings', query: "Which households have AUM over $1M and haven't had a meeting in the last 6 months?", tag: 'meeting' },
      { label: 'Concentration risk', query: "Are any clients flagged for concentration risk? Define as any single position over 15% of total holdings.", tag: 'risk' },
      { label: 'Expense ratio', query: "What's the asset-weighted average expense ratio? Assume 0.08% bonds, 0.04% stocks, 0% cash.", tag: 'analysis' },
      { label: 'AUM breakdown', query: "Show a bar chart of AUM across all households, sorted by size.", tag: 'analysis' },
    ];
  }

  const suggestions: Suggestion[] = [];
  const stale = daysSince(household.last_meeting_date);

  if (stale > 90) {
    suggestions.push({
      label: 'Prep for overdue meeting',
      query: `What are the key topics I should cover in my next meeting with ${household.name}? Summarize their current situation.`,
      tag: 'meeting',
    });
  }

  suggestions.push({
    label: 'Retirement projection',
    query: `Run a Monte Carlo on ${household.id}. 25-year horizon, 4.5% withdrawal rate, 10000 simulations. Show the distribution of ending balances.`,
    tag: 'planning',
  });

  suggestions.push({
    label: 'Latest meeting notes',
    query: `What were the key discussion topics in the most recent meeting with ${household.name}?`,
    tag: 'meeting',
  });

  suggestions.push({
    label: 'Insurance check',
    query: `What insurance coverage does ${household.name} have? Is anything worth reviewing?`,
    tag: 'analysis',
  });

  if (household.aum > 1_000_000) {
    suggestions.push({
      label: 'Concentration check',
      query: `Are there any concentration risk flags in the ${household.id} portfolio? Check if any single position exceeds 15%.`,
      tag: 'risk',
    });
  }

  return suggestions.slice(0, 4);
}

const tagColors: Record<string, string> = {
  analysis: 'bg-blue-50 text-blue-600',
  risk: 'bg-red-50 text-red-600',
  meeting: 'bg-emerald-50 text-emerald-700',
  planning: 'bg-orange-50 text-orange-600',
};

interface Props {
  household: Household | null;
  onSelect: (query: string) => void;
  disabled?: boolean;
}

export function SuggestedQuestions({ household, onSelect, disabled }: Props) {
  const suggestions = getSuggestions(household);

  return (
    <div className="px-6 pb-4">
      <div className="flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-[0.2em] text-stone-400 mb-2.5">
        <Zap size={11} style={{ color: '#FE5E0A' }} />
        <span>Suggested</span>
      </div>
      <div className="grid grid-cols-2 gap-1.5">
        {suggestions.map((s, i) => (
          <button
            key={i}
            onClick={() => !disabled && onSelect(s.query)}
            disabled={disabled}
            className="text-left px-3 py-2.5 rounded-xl border border-stone-200 hover:border-stone-300 hover:bg-stone-50 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <div className="flex items-center gap-1.5 mb-0.5">
              <span className={`text-xs px-1.5 py-0.5 rounded-md font-medium ${tagColors[s.tag]}`}>
                {s.tag}
              </span>
            </div>
            <div className="text-xs text-stone-700 leading-snug">{s.label}</div>
          </button>
        ))}
      </div>
    </div>
  );
}
