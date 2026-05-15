import React, { useState, useEffect, useRef } from 'react';
import SyntaxHighlighter from 'react-syntax-highlighter';
import { vs } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import { User, Bot, FileText, Code, ChevronDown, ChevronRight, Users, Activity, X, RefreshCw, CheckCircle, Layers, Database } from 'lucide-react';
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
      <div
        className="bg-white rounded-xl border border-stone-200 max-w-xl w-full p-5 shadow-xl"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-3">
          <span className="font-mono text-sm font-bold text-stone-700">
            [{citation.household_id}:{citation.source}]
          </span>
          <button onClick={onClose} className="text-stone-400 hover:text-stone-700">
            <X size={16} />
          </button>
        </div>
        <div className="text-sm text-stone-600 bg-[#FAFAF8] rounded-lg p-3 font-mono whitespace-pre-wrap border border-stone-100">
          {citation.snippet || '(Chunk content not available in this preview)'}
        </div>
      </div>
    </div>
  );
}

// ─── Code Panel ───────────────────────────────────────────────────────────────

function CodePanel({ executions }: { executions: CodeExecution[] }) {
  const [open, setOpen] = useState(true);
  if (!executions.length) return null;
  return (
    <div className="mt-3 border border-stone-200/80 rounded-lg text-xs overflow-hidden">
      <button
        className="w-full flex items-center gap-2 px-3 py-2 text-stone-500 hover:bg-stone-50 font-medium"
        onClick={() => setOpen(!open)}
      >
        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <Code size={12} />
        Python Execution ({executions.length})
      </button>
      {open && executions.map((ex, i) => (
        <div key={i} className="border-t border-stone-100">
          <div className="px-3 py-1 text-stone-400 bg-[#FAFAF8] text-xs font-mono">Code</div>
          <SyntaxHighlighter
            language="python"
            style={vs}
            customStyle={{ margin: 0, fontSize: '11px', background: '#fafaf8', padding: '8px 12px' }}
          >
            {ex.code || '# (code not captured)'}
          </SyntaxHighlighter>
          {ex.stdout && (
            <>
              <div className="px-3 py-1 text-stone-400 bg-[#FAFAF8] text-xs font-mono">Output</div>
              <pre className="px-3 py-2 text-xs font-mono text-stone-700 bg-white whitespace-pre-wrap">{ex.stdout}</pre>
            </>
          )}
          {ex.charts && ex.charts.length > 0 && ex.charts.map((chart, ci) => (
            <div key={ci} className="border-t border-stone-100 px-3 py-2">
              <img
                src={`data:image/png;base64,${chart}`}
                alt="Generated chart"
                className="w-full rounded-lg"
                style={{ maxWidth: '100%' }}
              />
              <div className="text-xs text-stone-400 mt-1 font-mono">Generated chart</div>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

// ─── Sources Panel ────────────────────────────────────────────────────────────

function SourcesPanel({ citations, onCitationClick }: { citations: Citation[]; onCitationClick: (c: Citation) => void }) {
  const [open, setOpen] = useState(true);
  if (!citations.length) return null;
  return (
    <div className="mt-3 border border-stone-200/80 rounded-lg text-xs overflow-hidden">
      <button
        className="w-full flex items-center gap-2 px-3 py-2 text-stone-500 hover:bg-stone-50 font-medium"
        onClick={() => setOpen(!open)}
      >
        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <FileText size={12} />
        Sources ({citations.length})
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

function MessageBubble({ msg, onCitationClick }: { msg: Message; onCitationClick: (c: Citation) => void }) {
  const isUser = msg.role === 'user';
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
          <div className="whitespace-pre-wrap">{msg.content}</div>
        </div>
        {msg.agentData && (
          <div className="mt-1">
            <SourcesPanel
              citations={msg.agentData.citations}
              onCitationClick={onCitationClick}
            />
            <CodePanel executions={msg.agentData.code_executions} />
          </div>
        )}
        <div className="text-xs text-stone-400 mt-1 px-1 font-mono">
          {new Date(msg.timestamp).toLocaleTimeString()}
          {msg.agentData && (
            <span className="ml-2 text-stone-300">
              {msg.agentData.inspector.latency_ms.toFixed(0)}ms
            </span>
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
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [reindexDone, setReindexDone] = useState(false);
  const [auditOpen, setAuditOpen] = useState(false);
  const [dataPanelOpen, setDataPanelOpen] = useState(false);
  const [streamStatus, setStreamStatus] = useState<{ phase: string; detail: string } | null>(null);
  const [modalCitation, setModalCitation] = useState<Citation | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetch(`${API_BASE}/households`)
      .then(r => r.json())
      .then(data => setHouseholds(data))
      .catch(console.error);
  }, []);

  useEffect(() => {
    setMessages([]);
    setInput('');
    setReindexDone(false);
    setDataPanelOpen(false);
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

    const userMsg: Message = {
      role: 'user',
      content: text,
      timestamp: new Date().toISOString(),
    };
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
          } catch (_) { /* malformed event, skip */ }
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
      const res = await fetch(`${API_BASE}/households/${activeHousehold.id}/reindex`, {
        method: 'POST',
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const refreshed = await fetch(`${API_BASE}/households`).then(r => r.json());
      setHouseholds(refreshed);
      const updated = refreshed.find((h: Household) => h.id === activeHousehold.id);
      if (updated) setActiveHousehold(updated);
      setReindexDone(true);
      const sysMsg: Message = {
        role: 'assistant',
        content: `Data refreshed for ${activeHousehold.name}. ${data.chunks_added} document chunks re-indexed. You can now ask questions about the latest data.`,
        timestamp: new Date().toISOString(),
      };
      setMessages([sysMsg]);
    } catch (err) {
      console.error('Reindex failed:', err);
    } finally {
      setReindexing(false);
    }
  };

  const chatHeader = activeHousehold
    ? `${activeHousehold.name} (${activeHousehold.id})`
    : 'Book-wide Query';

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

        <div className="px-3 pt-3 pb-1">
          <div className="flex items-center gap-1.5 text-[10px] font-medium text-stone-400 uppercase tracking-[0.2em] mb-2">
            <Users size={11} /> Households
          </div>
        </div>

        {/* Book-wide option */}
        <button
          onClick={() => setActiveHousehold(null)}
          className={`mx-2 mb-1 px-3 py-2 rounded-lg text-left transition-colors ${
            !activeHousehold
              ? 'bg-stone-900 text-white'
              : 'text-stone-600 hover:bg-stone-200/60'
          }`}
        >
          <div className="text-xs font-medium">All Households</div>
          <div className={`text-xs mt-0.5 ${!activeHousehold ? 'text-stone-400' : 'text-stone-400'}`}>
            Book-wide queries
          </div>
        </button>

        <div className="flex-1 overflow-y-auto px-2 pb-2">
          {households.map(h => {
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
                    <span className="w-1.5 h-1.5 rounded-full bg-amber-400 flex-shrink-0 ml-1" title="No meeting > 6 months" />
                  )}
                </div>
                <div className={`text-xs font-mono mt-0.5 ${isActive ? 'text-stone-400' : 'text-stone-400'}`}>
                  {fmtAUM(h.aum)}
                </div>
                <div className={`text-xs mt-0.5 ${isActive ? 'text-stone-500' : 'text-stone-400'}`}>
                  {fmtDate(h.last_meeting_date)}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Main Chat ───────────────────────────────────────────────── */}
      <div className="flex-1 flex flex-col min-w-0 bg-white">

        {/* Header */}
        <div className="px-6 py-3 border-b flex items-center gap-3" style={{ borderColor: 'rgba(0,0,0,0.07)' }}>
          <Activity size={16} style={{ color: '#FE5E0A' }} />
          <span className="text-sm font-semibold text-stone-800">{chatHeader}</span>
          {activeHousehold && (
            <span className="text-xs text-stone-400 font-mono">
              AUM: {fmtAUM(activeHousehold.aum)} · {activeHousehold.account_types.join(', ')}
            </span>
          )}
          <div className="flex-1" />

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
                onSelect={q => { setInput(q); }}
                disabled={loading}
              />
            </div>
          )}
          {messages.length > 0 && messages.map((m, i) => (
            <div key={i} className="px-6">
              <MessageBubble msg={m} onCitationClick={setModalCitation} />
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
                      <div
                        key={i}
                        className="w-1.5 h-1.5 bg-stone-300 rounded-full animate-bounce"
                        style={{ animationDelay: `${i * 0.15}s` }}
                      />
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
              rows={1}
              className="flex-1 border border-stone-200 rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:border-transparent resize-none bg-[#FAFAF8] text-stone-900 placeholder:text-stone-400"
              style={{ fontFamily: 'inherit', focusRingColor: '#FE5E0A' } as React.CSSProperties}
              onFocus={e => { e.target.style.boxShadow = '0 0 0 3px rgba(254,94,10,0.15)'; e.target.style.borderColor = 'rgba(254,94,10,0.4)'; }}
              onBlur={e => { e.target.style.boxShadow = ''; e.target.style.borderColor = ''; }}
              placeholder={
                activeHousehold
                  ? `Ask about ${activeHousehold.name}…`
                  : 'Ask about your full client book…'
              }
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
            Shift+Enter for newline · Citations are required for all factual claims
          </div>
        </div>
      </div>

      {/* ── Audit Drawer ───────────────────────────────────────────── */}
      {auditOpen && <AuditDrawer onClose={() => setAuditOpen(false)} />}

      {/* ── Data Panel ─────────────────────────────────────────────── */}
      {dataPanelOpen && activeHousehold && (
        <DataPanel
          household={activeHousehold}
          onClose={() => setDataPanelOpen(false)}
          onUpdated={handleHouseholdUpdated}
        />
      )}

      {/* ── Citation Modal ──────────────────────────────────────────── */}
      {modalCitation && (
        <CitationModal citation={modalCitation} onClose={() => setModalCitation(null)} />
      )}
    </div>
  );
}
