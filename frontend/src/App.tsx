import React, { useState, useEffect, useRef } from 'react';
import SyntaxHighlighter from 'react-syntax-highlighter';
import { vs } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import { User, Bot, FileText, Code, ChevronDown, ChevronRight, Users, Activity, X, RefreshCw, CheckCircle, Layers, Database } from 'lucide-react';
import { AuditDrawer } from './components/AuditDrawer';
import { DataPanel } from './components/DataPanel';
import { SuggestedQuestions } from './components/SuggestedQuestions';

// Use relative /api path — proxied by Vite to http://localhost:8000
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
  charts: string[];  // base64 PNG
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
  const typeColor = ext === 'pdf' ? 'bg-orange-50 text-orange-700 border-orange-200'
    : ext === 'md' ? 'bg-green-50 text-green-700 border-green-200'
    : 'bg-blue-50 text-blue-700 border-blue-200';
  return (
    <button
      onClick={onClick}
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border text-xs font-mono hover:opacity-80 transition-opacity ${typeColor}`}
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
        className="bg-white rounded border border-gray-200 max-w-xl w-full p-5 shadow-lg"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-3">
          <span className="font-mono text-sm font-bold text-gray-700">
            [{citation.household_id}:{citation.source}]
          </span>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-700">
            <X size={16} />
          </button>
        </div>
        <div className="text-sm text-gray-600 bg-gray-50 rounded p-3 font-mono whitespace-pre-wrap border border-gray-100">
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
    <div className="mt-3 border border-gray-200 rounded text-xs">
      <button
        className="w-full flex items-center gap-2 px-3 py-2 text-gray-600 hover:bg-gray-50 font-medium"
        onClick={() => setOpen(!open)}
      >
        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <Code size={12} />
        Python Execution ({executions.length})
      </button>
      {open && executions.map((ex, i) => (
        <div key={i} className="border-t border-gray-100">
          <div className="px-3 py-1 text-gray-400 bg-gray-50 text-xs font-mono">Code</div>
          <SyntaxHighlighter
            language="python"
            style={vs}
            customStyle={{ margin: 0, fontSize: '11px', background: '#fafafa', padding: '8px 12px' }}
          >
            {ex.code || '# (code not captured)'}
          </SyntaxHighlighter>
          {ex.stdout && (
            <>
              <div className="px-3 py-1 text-gray-400 bg-gray-50 text-xs font-mono">Output</div>
              <pre className="px-3 py-2 text-xs font-mono text-gray-700 bg-white whitespace-pre-wrap">{ex.stdout}</pre>
            </>
          )}
          {ex.charts && ex.charts.length > 0 && ex.charts.map((chart, ci) => (
            <div key={ci} className="border-t border-gray-100 px-3 py-2">
              <img
                src={`data:image/png;base64,${chart}`}
                alt="Generated chart"
                className="w-full rounded"
                style={{ maxWidth: '100%' }}
              />
              <div className="text-xs text-gray-400 mt-1 font-mono">Generated chart</div>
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
    <div className="mt-3 border border-gray-200 rounded text-xs">
      <button
        className="w-full flex items-center gap-2 px-3 py-2 text-gray-600 hover:bg-gray-50 font-medium"
        onClick={() => setOpen(!open)}
      >
        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <FileText size={12} />
        Sources ({citations.length})
      </button>
      {open && (
        <div className="px-3 py-2 flex flex-wrap gap-1 border-t border-gray-100">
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
        <div className="w-7 h-7 rounded-full bg-blue-600 flex items-center justify-center flex-shrink-0 mt-1">
          <Bot size={14} className="text-white" />
        </div>
      )}
      <div className={`max-w-2xl ${isUser ? 'max-w-md' : ''}`}>
        <div
          className={`px-4 py-3 rounded text-sm leading-relaxed ${
            isUser
              ? 'bg-[#2563EB] text-white'
              : msg.error
              ? 'bg-red-50 border border-red-200 text-red-800'
              : 'bg-gray-50 border border-gray-200 text-gray-900'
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
        <div className="text-xs text-gray-400 mt-1 px-1 font-mono">
          {new Date(msg.timestamp).toLocaleTimeString()}
          {msg.agentData && (
            <span className="ml-2 text-gray-300">
              {msg.agentData.inspector.latency_ms.toFixed(0)}ms
            </span>
          )}
        </div>
      </div>
      {isUser && (
        <div className="w-7 h-7 rounded-full bg-gray-200 flex items-center justify-center flex-shrink-0 mt-1">
          <User size={14} className="text-gray-600" />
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

  // Clear chat, data panel, and reindex state whenever household changes
  useEffect(() => {
    setMessages([]);
    setInput('');
    setReindexDone(false);
    setDataPanelOpen(false);
  }, [activeHousehold]);

  // Called by DataPanel when a household record is saved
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

        // Parse SSE events from buffer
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
      // Refresh the household list to reflect any AUM changes
      const refreshed = await fetch(`${API_BASE}/households`).then(r => r.json());
      setHouseholds(refreshed);
      const updated = refreshed.find((h: Household) => h.id === activeHousehold.id);
      if (updated) setActiveHousehold(updated);
      setReindexDone(true);
      // Add a system message into the chat confirming reindex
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
    <div
      className="flex h-screen bg-white text-gray-900"
      style={{ fontFamily: "'Inter', system-ui, sans-serif" }}
    >
      {/* ── Sidebar ─────────────────────────────────────────────────── */}
      <div className="w-56 border-r border-gray-200 flex flex-col flex-shrink-0">
        <div className="px-4 py-3 border-b border-gray-200">
          <div className="text-xs font-bold tracking-widest uppercase text-gray-500">LedgerMind</div>
          <div className="text-xs text-gray-400 mt-0.5">AI Wealth Intelligence</div>
        </div>

        <div className="px-3 pt-3 pb-1">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">
            <Users size={12} /> Households
          </div>
        </div>

        {/* Book-wide option */}
        <button
          onClick={() => setActiveHousehold(null)}
          className={`mx-2 mb-1 px-3 py-2 rounded text-left transition-colors text-xs ${
            !activeHousehold
              ? 'bg-[#2563EB] text-white'
              : 'text-gray-600 hover:bg-gray-100'
          }`}
        >
          <div className="font-medium">All Households</div>
          <div className={`text-xs ${!activeHousehold ? 'text-blue-100' : 'text-gray-400'}`}>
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
                className={`w-full px-3 py-2 rounded text-left transition-colors mb-0.5 ${
                  isActive ? 'bg-[#2563EB] text-white' : 'hover:bg-gray-100 text-gray-700'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium truncate">{h.name}</span>
                  {stale && !isActive && (
                    <span className="w-1.5 h-1.5 rounded-full bg-amber-400 flex-shrink-0 ml-1" title="No meeting > 6 months" />
                  )}
                </div>
                <div className={`text-xs font-mono mt-0.5 ${isActive ? 'text-blue-100' : 'text-gray-400'}`}>
                  {fmtAUM(h.aum)}
                </div>
                <div className={`text-xs mt-0.5 ${isActive ? 'text-blue-200' : 'text-gray-400'}`}>
                  {fmtDate(h.last_meeting_date)}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Main Chat ───────────────────────────────────────────────── */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <div className="px-6 py-3 border-b border-gray-200 flex items-center gap-3">
          <Activity size={16} className="text-[#2563EB]" />
          <span className="text-sm font-semibold text-gray-700">{chatHeader}</span>
          {activeHousehold && (
            <span className="text-xs text-gray-400 font-mono">
              AUM: {fmtAUM(activeHousehold.aum)} · {activeHousehold.account_types.join(', ')}
            </span>
          )}
          {/* Spacer */}
          <div className="flex-1" />
          {/* Audit log button — always visible */}
          <button
            onClick={() => setAuditOpen(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium border border-gray-200 text-gray-500 hover:border-gray-300 hover:text-gray-700 transition-colors"
          >
            <Layers size={12} /> Audit Log
          </button>
          {/* Manage Data button — only for a specific household */}
          {activeHousehold && (
            <button
              onClick={() => setDataPanelOpen(true)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium border border-gray-200 text-gray-500 hover:border-gray-300 hover:text-gray-700 transition-colors"
            >
              <Database size={12} /> Manage Data
            </button>
          )}
          {/* Reindex button — only shown when a specific household is selected */}
          {activeHousehold && (
            <button
              onClick={reindexHousehold}
              disabled={reindexing}
              title="Re-index documents for this household (use after updating files)"
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium border transition-colors ${
                reindexDone
                  ? 'border-green-200 text-green-700 bg-green-50'
                  : 'border-gray-200 text-gray-500 hover:border-gray-300 hover:text-gray-700 disabled:opacity-50'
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
        <div className="flex-1 overflow-y-auto py-6 space-y-6">
          {messages.length === 0 && (
            <div className="flex flex-col h-full">
              {/* Empty state hero */}
              <div className="flex-1 flex flex-col items-center justify-center text-gray-400 select-none px-6 pb-4">
                <Bot size={40} className="mb-3 opacity-20" />
                <p className="text-sm">
                  {activeHousehold ? `Ask about ${activeHousehold.name}` : 'Ask about your full client book'}
                </p>
                <p className="text-xs mt-1 text-gray-300">Every answer is cited. Every number comes from executed code.</p>
              </div>
              {/* Suggested questions */}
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
              <div className="w-7 h-7 rounded-full bg-blue-600 flex items-center justify-center flex-shrink-0 mt-1">
                <Bot size={14} className="text-white" />
              </div>
              <div className="bg-gray-50 border border-gray-200 px-4 py-3 rounded">
                {streamStatus ? (
                  <div className="flex items-center gap-2 text-xs text-gray-600">
                    <div className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse" />
                    <span className="font-mono">{streamStatus.detail}</span>
                  </div>
                ) : (
                  <div className="flex gap-1">
                    {[0, 1, 2].map(i => (
                      <div
                        key={i}
                        className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce"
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
        <div className="px-6 py-4 border-t border-gray-200">
          <div className="flex gap-2">
            <textarea
              rows={1}
              className="flex-1 border border-gray-300 rounded px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB] focus:border-transparent resize-none"
              style={{ fontFamily: 'inherit' }}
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
              className="bg-[#2563EB] text-white px-5 py-2 rounded text-sm font-semibold hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              Send
            </button>
          </div>
          <div className="text-xs text-gray-400 mt-1.5">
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
