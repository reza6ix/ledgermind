import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import SyntaxHighlighter from 'react-syntax-highlighter';
import { vs } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import {
  User, Bot, FileText, ChevronDown, ChevronRight, Users, Activity,
  X, RefreshCw, CheckCircle, Layers, Database, Copy, Check, Search,
  TrendingUp, CalendarCheck, Trash2,
} from 'lucide-react';
import { AuditDrawer } from './components/AuditDrawer';
import { DataPanel } from './components/DataPanel';
import { SuggestedQuestions } from './components/SuggestedQuestions';

const API_BASE = '/api';

// ─── Types ────────────────────────────────────────────────────────────────────

interface Household {
  id: string;
  name: string;
  aum: number;
  last_meeting_date: string;
  account_types: string[];
}

interface Citation {
  household_id: string;
  source: string;
  snippet: string;
}

interface CodeExecution {
  language: string;
  code: string;
  stdout: string;
  charts: string[];
}

interface InspectorData {
  retrieval: unknown[];
  tool_calls: { tool: string; output_preview: string }[];
  latency_ms: number;
  tokens: number;
}

interface AgentResponse {
  answer: string;
  citations: Citation[];
  code_executions: CodeExecution[];
  inspector: InspectorData;
}

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  agentData?: AgentResponse;
  error?: boolean;
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmtAUM(n: number) {
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(0)}K`;
  return `$${n.toFixed(0)}`;
}

function fmtDate(s: string) {
  if (!s) return '—';
  const d = new Date(s + 'T00:00:00');
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function daysSince(s: string) {
  if (!s) return 9999;
  const d = new Date(s + 'T00:00:00');
  return Math.floor((Date.now() - d.getTime()) / 86400000);
}

// ─── Markdown Components ──────────────────────────────────────────────────────

const mdLight = {
  p: ({ children }: { children?: React.ReactNode }) => <p className="mb-2 last:mb-0 leading-relaxed">{children}</p>,
  strong: ({ children }: { children?: React.ReactNode }) => <strong className="font-semibold text-stone-900">{children}</strong>,
  em: ({ children }: { children?: React.ReactNode }) => <em className="italic">{children}</em>,
  ul: ({ children }: { children?: React.ReactNode }) => <ul className="list-disc pl-4 space-y-0.5 mb-2">{children}</ul>,
  ol: ({ children }: { children?: React.ReactNode }) => <ol className="list-decimal pl-4 space-y-0.5 mb-2">{children}</ol>,
  li: ({ children }: { children?: React.ReactNode }) => <li className="text-stone-800">{children}</li>,
  h1: ({ children }: { children?: React.ReactNode }) => <h1 className="text-base font-semibold text-stone-900 mb-1 mt-2">{children}</h1>,
  h2: ({ children }: { children?: React.ReactNode }) => <h2 className="text-sm font-semibold text-stone-900 mb-1 mt-2">{children}</h2>,
  h3: ({ children }: { children?: React.ReactNode }) => <h3 className="text-sm font-medium text-stone-800 mb-1 mt-1">{children}</h3>,
  code: ({ children }: { children?: React.ReactNode }) => <code className="font-mono text-xs bg-stone-100 px-1 py-0.5 rounded text-stone-700">{children}</code>,
  // Never show raw code blocks in advisor chat — agent should use run_python tool instead
  pre: () => null,
  blockquote: ({ children }: { children?: React.ReactNode }) => <blockquote className="border-l-2 border-stone-300 pl-3 text-stone-600 italic my-1">{children}</blockquote>,
  hr: () => <hr className="border-stone-200 my-2" />,
};

// ─── Citation Chip ────────────────────────────────────────────────────────────

function CitationChip({ citation, onClick }: { citation: Citation; onClick: () => void }) {
  const ext = citation.source.split('.').pop()?.toLowerCase();
  const typeColor = ext === 'pdf'
    ? 'bg-orange-50 text-orange-700 border-orange-200'
    : ext === 'md'
    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
    : 'bg-stone-100 text-stone-600 border-stone-200';
  return (
    <button
      onClick={onClick}
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-xs font-mono hover:opacity-80 transition-opacity ${typeColor}`}
    >
      <FileText size={10} />
      {citation.household_id}:{citation.source}
    </button>
  );
}

// ─── Citation Modal ───────────────────────────────────────────────────────────

function CitationModal({ citation, onClose }: { citation: Citation; onClose: () => void }) {
  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-white rounded-xl border border-stone-200 max-w-xl w-full p-5 shadow-xl" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-3">
          <span className="font-mono text-sm font-bold text-stone-700">[{citation.household_id}:{citation.source}]</span>
          <button onClick={onClose} className="text-stone-400 hover:text-stone-700"><X size={16} /></button>
        </div>
        <div className="text-sm text-stone-600 bg-[#FAFAF8] rounded-lg p-3 font-mono whitespace-pre-wrap border border-stone-100">
          {citation.snippet || '(Chunk content not available in this preview)'}
        </div>
      </div>
    </div>
  );
}

// ─── Chart Lightbox ───────────────────────────────────────────────────────────

function ChartLightbox({ src, onClose }: { src: string; onClose: () => void }) {
  return (
    <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-[100] p-8 cursor-zoom-out" onClick={onClose}>
      <img
        src={`data:image/png;base64,${src}`}
        alt="Chart"
        className="max-w-full max-h-full rounded-xl shadow-2xl"
        onClick={e => e.stopPropagation()}
      />
    </div>
  );
}

// ─── Sources Panel ────────────────────────────────────────────────────────────

function SourcesPanel({ citations, onCitationClick }: { citations: Citation[]; onCitationClick: (c: Citation) => void }) {
  const [open, setOpen] = useState(false);
  if (!citations.length) return null;
  return (
    <div className="mt-2 border border-stone-200/80 rounded-lg text-xs overflow-hidden">
      <button
        className="w-full flex items-center gap-2 px-3 py-1.5 text-stone-400 hover:bg-stone-50 font-medium"
        onClick={() => setOpen(!open)}
      >
        {open ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
        <FileText size={11} />
        {citations.length} source{citations.length > 1 ? 's' : ''}
      </button>
      {open && (
        <div className="px-3 py-2 flex flex-wrap gap-1 border-t border-stone-100">
          {citations.map((c, i) => (
            <CitationChip key={i} citation={c} onClick={() => onCitationClick(c)} />
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Message Bubble ───────────────────────────────────────────────────────────

function MessageBubble({
  msg,
  onCitationClick,
  onChartClick,
}: {
  msg: Message;
  onCitationClick: (c: Citation) => void;
  onChartClick: (src: string) => void;
}) {
  const [copied, setCopied] = useState(false);
  const isUser = msg.role === 'user';

  const charts = msg.agentData?.code_executions?.flatMap(ex => ex.charts) ?? [];
  const wasCalculated = (msg.agentData?.code_executions?.length ?? 0) > 0;

  const copyAnswer = () => {
    navigator.clipboard.writeText(msg.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}>
      {!isUser && (
        <div
          className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mt-1"
          style={{ background: 'linear-gradient(to bottom, #FF7F50, #F04000)' }}
        >
          <Bot size={14} className="text-white" />
        </div>
      )}

      <div className={`max-w-2xl ${isUser ? 'max-w-md' : ''}`}>
        <div
          className={`px-4 py-3 rounded-xl text-sm leading-relaxed ${
            isUser
              ? 'bg-stone-900 text-white'
              : msg.error
              ? 'bg-red-50 border border-red-200 text-red-800'
              : 'bg-[#FAFAF8] border border-stone-200/80 text-stone-900'
          }`}
        >
          {isUser ? (
            <div className="whitespace-pre-wrap">{msg.content}</div>
          ) : (
            <>
              <ReactMarkdown components={mdLight as never}>{msg.content}</ReactMarkdown>
              {charts.map((chart, i) => (
                <img
                  key={i}
                  src={`data:image/png;base64,${chart}`}
                  alt="Analysis chart"
                  className="w-full rounded-lg mt-3 cursor-zoom-in border border-stone-200/60"
                  onClick={() => onChartClick(chart)}
                  title="Click to expand"
                />
              ))}
            </>
          )}
        </div>

        {/* Action row */}
        {!isUser && !msg.error && (
          <div className="flex items-center gap-3 mt-1 px-1">
            {wasCalculated && (
              <span className="inline-flex items-center gap-1 text-[10px] text-stone-400">
                <CheckCircle size={9} style={{ color: '#FE5E0A' }} /> Verified by code
              </span>
            )}
            <button
              onClick={copyAnswer}
              className="inline-flex items-center gap-1 text-[10px] text-stone-400 hover:text-stone-600 transition-colors ml-auto"
            >
              {copied ? <><Check size={9} /> Copied</> : <><Copy size={9} /> Copy</>}
            </button>
          </div>
        )}

        {msg.agentData && (
          <SourcesPanel citations={msg.agentData.citations} onCitationClick={onCitationClick} />
        )}

        <div className="text-[10px] text-stone-400 mt-1 px-1 font-mono">
          {new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          {msg.agentData && (
            <span className="ml-2 text-stone-300">{msg.agentData.inspector.latency_ms.toFixed(0)}ms</span>
          )}
        </div>
      </div>

      {isUser && (
        <div className="w-7 h-7 rounded-full bg-stone-200 flex items-center justify-center flex-shrink-0 mt-1">
          <User size={14} className="text-stone-600" />
        </div>
      )}
    </div>
  );
}

// ─── Main App ─────────────────────────────────────────────────────────────────

export default function App() {
  const [households, setHouseholds] = useState<Household[]>([]);
  const [activeHousehold, setActiveHousehold] = useState<Household | null>(null);
  // Per-tab chat history keyed by household id (null → '__book__')
  const [chatHistory, setChatHistory] = useState<Record<string, Message[]>>({});
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [reindexDone, setReindexDone] = useState(false);
  const [auditOpen, setAuditOpen] = useState(false);
  const [dataPanelOpen, setDataPanelOpen] = useState(false);
  const [streamStatus, setStreamStatus] = useState<{ phase: string; detail: string } | null>(null);
  const [modalCitation, setModalCitation] = useState<Citation | null>(null);
  const [lightboxChart, setLightboxChart] = useState<string | null>(null);
  const [householdSearch, setHouseholdSearch] = useState('');
  const [loggingMeeting, setLoggingMeeting] = useState(false);
  const [meetingLogged, setMeetingLogged] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    fetch(`${API_BASE}/households`)
      .then(r => r.json())
      .then(data => setHouseholds(data))
      .catch(console.error);
  }, []);

  // Key for current tab's chat history
  const chatKey = activeHousehold?.id ?? '__book__';
  const messages = chatHistory[chatKey] ?? [];

  const setMessages = (fn: ((prev: Message[]) => Message[]) | Message[]) => {
    setChatHistory(prev => {
      const current = prev[chatKey] ?? [];
      const updated = typeof fn === 'function' ? fn(current) : fn;
      return { ...prev, [chatKey]: updated };
    });
  };

  const clearChat = () => setChatHistory(prev => ({ ...prev, [chatKey]: [] }));

  // Only reset panel state (not chat) when switching tabs
  useEffect(() => {
    setInput('');
    setReindexDone(false);
    setDataPanelOpen(false);
  }, [activeHousehold]);

  // Focus input when switching households
  useEffect(() => {
    inputRef.current?.focus();
  }, [activeHousehold]);

  const handleHouseholdUpdated = (updated: Household) => {
    setHouseholds(prev => prev.map(h => h.id === updated.id ? updated : h).sort((a, b) => b.aum - a.aum));
    setActiveHousehold(updated);
  };

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || loading) return;

    const userMsg: Message = { role: 'user', content: text, timestamp: new Date().toISOString() };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);
    setStreamStatus({ phase: 'retrieving', detail: 'Searching documents…' });

    try {
      const body = { message: text, household_id: activeHousehold?.id || null };
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      if (!res.body) throw new Error('No response body');

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split('\n\n');
        buffer = events.pop() ?? '';

        for (const eventBlock of events) {
          if (!eventBlock.trim()) continue;
          const lines = eventBlock.split('\n');
          let eventType = 'message';
          let dataLine = '';
          for (const line of lines) {
            if (line.startsWith('event: ')) eventType = line.slice(7).trim();
            if (line.startsWith('data: ')) dataLine = line.slice(6).trim();
          }
          if (!dataLine) continue;
          try {
            const payload = JSON.parse(dataLine);
            if (eventType === 'status') {
              setStreamStatus(payload);
            } else if (eventType === 'result') {
              const data = payload as AgentResponse;
              setMessages(prev => [...prev, {
                role: 'assistant',
                content: data.answer,
                timestamp: new Date().toISOString(),
                agentData: data,
              }]);
              setStreamStatus(null);
            }
          } catch (_) { /* skip */ }
        }
      }
    } catch (err) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Error: ${err instanceof Error ? err.message : 'Unknown error'}`,
        timestamp: new Date().toISOString(),
        error: true,
      }]);
      setStreamStatus(null);
    } finally {
      setLoading(false);
      setStreamStatus(null);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const reindexHousehold = async () => {
    if (!activeHousehold || reindexing) return;
    setReindexing(true);
    setReindexDone(false);
    try {
      const res = await fetch(`${API_BASE}/households/${activeHousehold.id}/reindex`, { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const refreshed = await fetch(`${API_BASE}/households`).then(r => r.json());
      setHouseholds(refreshed);
      const updated = refreshed.find((h: Household) => h.id === activeHousehold.id);
      if (updated) setActiveHousehold(updated);
      setReindexDone(true);
      setMessages([{
        role: 'assistant',
        content: `Data refreshed for ${activeHousehold.name}. ${data.chunks_added} document chunks re-indexed.`,
        timestamp: new Date().toISOString(),
      }]);
    } catch (err) {
      console.error('Reindex failed:', err);
    } finally {
      setReindexing(false);
    }
  };

  const logMeetingToday = async () => {
    if (!activeHousehold || loggingMeeting) return;
    setLoggingMeeting(true);
    try {
      const today = new Date().toISOString().split('T')[0];
      await fetch(`${API_BASE}/households/${activeHousehold.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ last_meeting_date: today }),
      });
      const refreshed = await fetch(`${API_BASE}/households`).then(r => r.json());
      setHouseholds(refreshed);
      const updated = refreshed.find((h: Household) => h.id === activeHousehold.id);
      if (updated) setActiveHousehold(updated);
      setMeetingLogged(true);
      setTimeout(() => setMeetingLogged(false), 3000);
    } finally {
      setLoggingMeeting(false);
    }
  };

  const totalAUM = households.reduce((s, h) => s + h.aum, 0);
  const filteredHouseholds = households.filter(h =>
    h.name.toLowerCase().includes(householdSearch.toLowerCase())
  );

  return (
    <div className="flex h-screen text-stone-900" style={{ background: '#F5F3EF', fontFamily: "'Inter', system-ui, sans-serif" }}>

      {/* ── Sidebar ─────────────────────────────────────────────────── */}
      <div className="w-56 border-r flex flex-col flex-shrink-0" style={{ borderColor: 'rgba(0,0,0,0.07)', background: '#F5F3EF' }}>

        {/* Logo */}
        <div className="px-4 py-4 border-b" style={{ borderColor: 'rgba(0,0,0,0.07)' }}>
          <div className="font-serif text-lg text-stone-900 leading-tight" style={{ fontFamily: "'Linux Libertine', Georgia, serif" }}>
            LedgerMind
          </div>
          <div className="text-[10px] font-medium uppercase tracking-[0.2em] text-stone-400 mt-0.5">
            AI Wealth Intelligence
          </div>
        </div>

        {/* Search */}
        <div className="px-3 pt-3 pb-2">
          <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-white border border-stone-200/80">
            <Search size={11} className="text-stone-400 flex-shrink-0" />
            <input
              type="text"
              placeholder="Search households…"
              value={householdSearch}
              onChange={e => setHouseholdSearch(e.target.value)}
              className="flex-1 text-xs bg-transparent outline-none text-stone-700 placeholder:text-stone-400 min-w-0"
            />
          </div>
        </div>

        {/* Label */}
        <div className="px-3 pb-1">
          <div className="flex items-center gap-1.5 text-[10px] font-medium text-stone-400 uppercase tracking-[0.2em]">
            <Users size={11} /> Households
          </div>
        </div>

        {/* Book-wide option */}
        {!householdSearch && (
          <button
            onClick={() => setActiveHousehold(null)}
            className={`mx-2 mb-1 px-3 py-2 rounded-lg text-left transition-colors ${
              !activeHousehold ? 'bg-stone-900 text-white' : 'text-stone-600 hover:bg-stone-200/60'
            }`}
          >
            <div className="text-xs font-medium">All Households</div>
            <div className="text-xs mt-0.5 text-stone-400">Book-wide queries</div>
          </button>
        )}

        {/* Household list */}
        <div className="flex-1 overflow-y-auto px-2 pb-2">
          {filteredHouseholds.map(h => {
            const stale = daysSince(h.last_meeting_date) > 180;
            const isActive = activeHousehold?.id === h.id;
            return (
              <button
                key={h.id}
                onClick={() => setActiveHousehold(h)}
                className={`w-full px-3 py-2.5 rounded-lg text-left transition-colors mb-0.5 ${
                  isActive ? 'bg-stone-900 text-white' : 'hover:bg-stone-200/60 text-stone-700'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium truncate">{h.name}</span>
                  {stale && !isActive && (
                    <span className="w-1.5 h-1.5 rounded-full bg-amber-400 flex-shrink-0 ml-1" title="No meeting in 6+ months" />
                  )}
                </div>
                <div className="text-xs font-mono mt-0.5 text-stone-400">{fmtAUM(h.aum)}</div>
                <div className="text-xs mt-0.5 text-stone-400">{fmtDate(h.last_meeting_date)}</div>
              </button>
            );
          })}
          {filteredHouseholds.length === 0 && householdSearch && (
            <div className="text-xs text-stone-400 px-3 py-4 text-center">No match for "{householdSearch}"</div>
          )}
        </div>

        {/* Book stats footer */}
        {households.length > 0 && (
          <div className="border-t px-4 py-3 flex-shrink-0" style={{ borderColor: 'rgba(0,0,0,0.07)' }}>
            <div className="flex items-center gap-1.5 mb-1">
              <TrendingUp size={11} style={{ color: '#FE5E0A' }} />
              <span className="text-[10px] font-medium uppercase tracking-[0.2em] text-stone-400">Book Total</span>
            </div>
            <div className="text-sm font-semibold text-stone-800">{fmtAUM(totalAUM)}</div>
            <div className="text-xs text-stone-400">{households.length} households</div>
          </div>
        )}
      </div>

      {/* ── Main Chat ───────────────────────────────────────────────── */}
      <div className="flex-1 flex flex-col min-w-0 bg-white">

        {/* Header */}
        <div className="px-6 py-3 border-b flex items-center gap-3" style={{ borderColor: 'rgba(0,0,0,0.07)' }}>
          <Activity size={16} style={{ color: '#FE5E0A' }} />
          <div>
            <span className="text-sm font-semibold text-stone-800">
              {activeHousehold ? activeHousehold.name : 'Book-wide Query'}
            </span>
            {activeHousehold && (
              <span className="ml-2 text-xs text-stone-400 font-mono">{activeHousehold.id}</span>
            )}
          </div>
          {activeHousehold && (
            <span className="text-xs text-stone-400 font-mono">
              {fmtAUM(activeHousehold.aum)} · {activeHousehold.account_types.join(', ')}
            </span>
          )}
          <div className="flex-1" />

          {/* Clear current chat */}
          {messages.length > 0 && (
            <button
              onClick={clearChat}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-stone-200 text-stone-400 hover:border-red-200 hover:text-red-500 hover:bg-red-50 transition-colors"
              title="Clear this conversation"
            >
              <Trash2 size={12} /> New chat
            </button>
          )}

          <button
            onClick={() => setAuditOpen(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-stone-200 text-stone-500 hover:border-stone-300 hover:text-stone-700 hover:bg-stone-50 transition-colors"
          >
            <Layers size={12} /> Audit Log
          </button>

          {activeHousehold && (
            <button
              onClick={() => setDataPanelOpen(true)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-stone-200 text-stone-500 hover:border-stone-300 hover:text-stone-700 hover:bg-stone-50 transition-colors"
            >
              <Database size={12} /> Manage Data
            </button>
          )}

          {activeHousehold && (
            <button
              onClick={reindexHousehold}
              disabled={reindexing}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                reindexDone
                  ? 'border-emerald-200 text-emerald-700 bg-emerald-50'
                  : 'border-stone-200 text-stone-500 hover:border-stone-300 hover:text-stone-700 disabled:opacity-50'
              }`}
            >
              {reindexDone
                ? <><CheckCircle size={12} /> Up to date</>
                : reindexing
                ? <><RefreshCw size={12} className="animate-spin" /> Re-indexing…</>
                : <><RefreshCw size={12} /> Refresh data</>
              }
            </button>
          )}
        </div>

        {/* Client context strip */}
        {activeHousehold && (
          <div className="px-6 py-2 border-b flex items-center gap-4 text-xs" style={{ borderColor: 'rgba(0,0,0,0.05)', background: '#FAFAF8' }}>
            <span className="text-stone-400">
              Last meeting:{' '}
              <span className={`font-medium ${daysSince(activeHousehold.last_meeting_date) > 180 ? 'text-amber-600' : 'text-stone-700'}`}>
                {fmtDate(activeHousehold.last_meeting_date)}
                {daysSince(activeHousehold.last_meeting_date) > 180 && ' · overdue'}
              </span>
            </span>
            <span className="text-stone-300">·</span>
            <span className="text-stone-400">
              AUM: <span className="font-medium text-stone-700">{fmtAUM(activeHousehold.aum)}</span>
            </span>
            <span className="text-stone-300">·</span>
            <span className="text-stone-400">
              Accounts: <span className="font-medium text-stone-700">{activeHousehold.account_types.join(', ')}</span>
            </span>
            <div className="flex-1" />
            {/* Log meeting button */}
            <button
              onClick={logMeetingToday}
              disabled={loggingMeeting}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium border transition-all ${
                meetingLogged
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                  : 'border-stone-200 text-stone-500 hover:text-stone-800 hover:border-stone-300 hover:bg-white disabled:opacity-50'
              }`}
            >
              {meetingLogged
                ? <><CheckCircle size={11} /> Meeting logged</>
                : loggingMeeting
                ? <><RefreshCw size={11} className="animate-spin" /> Logging…</>
                : <><CalendarCheck size={11} /> Log meeting today</>
              }
            </button>
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 overflow-y-auto py-6 space-y-6 bg-white">
          {messages.length === 0 && (
            <div className="flex flex-col h-full">
              <div className="flex-1 flex flex-col items-center justify-center select-none px-6 pb-4">
                <div
                  className="w-10 h-10 rounded-full flex items-center justify-center mb-4 opacity-20"
                  style={{ background: 'linear-gradient(to bottom, #FF7F50, #F04000)' }}
                >
                  <Bot size={20} className="text-white" />
                </div>
                <p className="text-sm text-stone-500">
                  {activeHousehold ? `Ask about ${activeHousehold.name}` : 'Ask about your full client book'}
                </p>
                <p className="text-xs mt-1 text-stone-300">Every answer is cited. Every number comes from executed code.</p>
              </div>
              <SuggestedQuestions
                household={activeHousehold}
                onSelect={q => { setInput(q); inputRef.current?.focus(); }}
                disabled={loading}
              />
            </div>
          )}

          {messages.length > 0 && messages.map((m, i) => (
            <div key={i} className="px-6">
              <MessageBubble
                msg={m}
                onCitationClick={setModalCitation}
                onChartClick={setLightboxChart}
              />
            </div>
          ))}

          {loading && (
            <div className="flex gap-3 justify-start px-6">
              <div
                className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mt-1"
                style={{ background: 'linear-gradient(to bottom, #FF7F50, #F04000)' }}
              >
                <Bot size={14} className="text-white" />
              </div>
              <div className="bg-[#FAFAF8] border border-stone-200/80 px-4 py-3 rounded-xl">
                {streamStatus ? (
                  <div className="flex items-center gap-2 text-xs text-stone-500">
                    <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ background: '#FE5E0A' }} />
                    <span className="font-mono">{streamStatus.detail}</span>
                  </div>
                ) : (
                  <div className="flex gap-1">
                    {[0, 1, 2].map(i => (
                      <div key={i} className="w-1.5 h-1.5 bg-stone-300 rounded-full animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        <div className="px-6 py-4 border-t bg-white" style={{ borderColor: 'rgba(0,0,0,0.07)' }}>
          <div className="flex gap-2">
            <textarea
              ref={inputRef}
              rows={1}
              className="flex-1 border border-stone-200 rounded-xl px-4 py-2.5 text-sm focus:outline-none resize-none bg-[#FAFAF8] text-stone-900 placeholder:text-stone-400 transition-shadow"
              style={{ fontFamily: 'inherit' }}
              onFocus={e => { e.target.style.boxShadow = '0 0 0 3px rgba(254,94,10,0.15)'; e.target.style.borderColor = 'rgba(254,94,10,0.4)'; }}
              onBlur={e => { e.target.style.boxShadow = ''; e.target.style.borderColor = ''; }}
              placeholder={activeHousehold ? `Ask about ${activeHousehold.name}…` : 'Ask about your full client book…'}
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
            />
            <button
              onClick={sendMessage}
              disabled={loading || !input.trim()}
              className="btn-orange px-5 py-2 rounded-xl text-sm font-semibold disabled:opacity-40 disabled:cursor-not-allowed"
            >
              Send
            </button>
          </div>
          <div className="text-xs text-stone-400 mt-1.5">
            Press Enter to send · Shift+Enter for newline
          </div>
        </div>
      </div>

      {/* ── Overlays ────────────────────────────────────────────────── */}
      {auditOpen && <AuditDrawer onClose={() => setAuditOpen(false)} />}

      {dataPanelOpen && activeHousehold && (
        <DataPanel
          household={activeHousehold}
          onClose={() => setDataPanelOpen(false)}
          onUpdated={handleHouseholdUpdated}
        />
      )}

      {modalCitation && (
        <CitationModal citation={modalCitation} onClose={() => setModalCitation(null)} />
      )}

      {lightboxChart && (
        <ChartLightbox src={lightboxChart} onClose={() => setLightboxChart(null)} />
      )}
    </div>
  );
}
