import React, { useState, useEffect } from 'react';
import SyntaxHighlighter from 'react-syntax-highlighter';
import { vs } from 'react-syntax-highlighter/dist/esm/styles/hljs';
import { X, ChevronDown, ChevronRight, FileText, Code, Layers } from 'lucide-react';

const API_BASE = '/api';

interface AuditRun {
  id: string;
  timestamp: string;
  household_id: string | null;
  household_name: string;
  query: string;
  tool_calls: { tool: string; args_keys: string[]; output_preview: string }[];
  citations: string[];
  latency_ms: number;
  tokens_in: number;
  tokens_out: number;
}

interface AuditRunDetail extends AuditRun {
  final_answer: string;
  code_executed: string | null;
  retrieved_chunks: string;
}

function relativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const s = Math.floor(diff / 1000);
  if (s < 60) return `${s}s ago`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

function ToolBadge({ tool }: { tool: string }) {
  const colors: Record<string, string> = {
    search_documents: 'bg-blue-50 text-blue-700',
    run_python: 'bg-purple-50 text-purple-700',
    list_clients: 'bg-stone-100 text-stone-600',
    get_client_record: 'bg-stone-100 text-stone-600',
  };
  return (
    <span className={`px-1.5 py-0.5 rounded-md text-xs font-mono ${colors[tool] || 'bg-stone-100 text-stone-600'}`}>
      {tool}
    </span>
  );
}

function RunRow({ run, onSelect, isSelected }: { run: AuditRun; onSelect: () => void; isSelected: boolean }) {
  return (
    <button
      onClick={onSelect}
      className={`w-full text-left px-4 py-3 border-b hover:bg-stone-50 transition-colors ${
        isSelected ? 'bg-orange-50 border-l-2 border-l-[#FE5E0A]' : ''
      }`}
      style={{ borderBottomColor: 'rgba(0,0,0,0.06)' }}
    >
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs font-medium text-stone-500 font-mono">{run.household_name}</span>
        <div className="flex items-center gap-2">
          <span className="text-xs font-mono" style={{ color: '#FE5E0A' }}>{run.latency_ms?.toFixed(0)}ms</span>
          <span className="text-xs text-stone-400">{relativeTime(run.timestamp)}</span>
        </div>
      </div>
      <div className="text-xs text-stone-700 truncate">{run.query}</div>
      <div className="flex items-center gap-1.5 mt-1.5">
        {run.tool_calls?.map((tc, i) => <ToolBadge key={i} tool={tc.tool} />)}
        {run.citations?.length > 0 && (
          <span className="text-xs text-stone-400 flex items-center gap-0.5">
            <FileText size={10} /> {run.citations.length}
          </span>
        )}
      </div>
    </button>
  );
}

function RunDetail({ runId }: { runId: string }) {
  const [detail, setDetail] = useState<AuditRunDetail | null>(null);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({ answer: true });

  useEffect(() => {
    fetch(`${API_BASE}/audit/${runId}`)
      .then(r => r.json())
      .then(setDetail)
      .catch(console.error);
  }, [runId]);

  if (!detail) {
    return <div className="p-4 text-xs text-stone-400 font-mono">Loading…</div>;
  }

  const toggle = (k: string) => setExpanded(prev => ({ ...prev, [k]: !prev[k] }));

  return (
    <div className="text-xs divide-y" style={{ borderColor: 'rgba(0,0,0,0.06)' }}>
      {/* Meta */}
      <div className="px-4 py-3 space-y-1 bg-[#FAFAF8]">
        <div className="flex justify-between">
          <span className="text-stone-400 font-mono">id</span>
          <span className="font-mono text-stone-600 text-xs">{detail.id.slice(0, 8)}…</span>
        </div>
        <div className="flex justify-between">
          <span className="text-stone-400 font-mono">household</span>
          <span className="font-mono text-stone-700">{detail.household_name || 'Book-wide'}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-stone-400 font-mono">latency</span>
          <span className="font-mono" style={{ color: '#FE5E0A' }}>{detail.latency_ms?.toFixed(0)}ms</span>
        </div>
        <div className="flex justify-between">
          <span className="text-stone-400 font-mono">timestamp</span>
          <span className="font-mono text-stone-600">{new Date(detail.timestamp).toLocaleString()}</span>
        </div>
      </div>

      {/* Query */}
      <div className="px-4 py-3">
        <div className="text-stone-400 font-mono mb-1">query</div>
        <div className="text-stone-800">{detail.query}</div>
      </div>

      {/* Tool calls */}
      {detail.tool_calls?.length > 0 && (
        <div className="px-4 py-3">
          <button
            className="flex items-center gap-1 text-stone-500 font-mono mb-2 w-full text-left"
            onClick={() => toggle('tools')}
          >
            {expanded.tools ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
            tool calls ({detail.tool_calls.length})
          </button>
          {expanded.tools && (
            <div className="space-y-2 ml-3">
              {detail.tool_calls.map((tc, i) => (
                <div key={i} className="border-l-2 border-stone-200 pl-2">
                  <div className="flex items-center gap-1.5 mb-0.5">
                    <span className="text-stone-400 font-mono">{i + 1}.</span>
                    <ToolBadge tool={tc.tool} />
                    <span className="text-stone-400 font-mono">({tc.args_keys?.join(', ')})</span>
                  </div>
                  {tc.output_preview && (
                    <div className="text-stone-500 font-mono text-xs mt-0.5 truncate">{tc.output_preview}</div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Code */}
      {detail.code_executed && (
        <div className="px-4 py-3">
          <button
            className="flex items-center gap-1 text-stone-500 font-mono mb-2 w-full text-left"
            onClick={() => toggle('code')}
          >
            {expanded.code ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
            <Code size={11} /> code executed
          </button>
          {expanded.code && (
            <SyntaxHighlighter
              language="python"
              style={vs}
              customStyle={{ margin: 0, fontSize: '10px', background: '#FAFAF8', borderRadius: '8px', padding: '8px' }}
            >
              {detail.code_executed}
            </SyntaxHighlighter>
          )}
        </div>
      )}

      {/* Citations */}
      {detail.citations?.length > 0 && (
        <div className="px-4 py-3">
          <div className="text-stone-400 font-mono mb-1">citations ({detail.citations.length})</div>
          <div className="flex flex-wrap gap-1">
            {detail.citations.map((c, i) => (
              <span key={i} className="px-1.5 py-0.5 rounded-md bg-orange-50 text-orange-700 font-mono text-xs">[{c}]</span>
            ))}
          </div>
        </div>
      )}

      {/* Final answer */}
      <div className="px-4 py-3">
        <button
          className="flex items-center gap-1 text-stone-500 font-mono mb-2 w-full text-left"
          onClick={() => toggle('answer')}
        >
          {expanded.answer ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
          final answer
        </button>
        {expanded.answer && (
          <div className="text-stone-700 leading-relaxed whitespace-pre-wrap">{detail.final_answer}</div>
        )}
      </div>
    </div>
  );
}

export function AuditDrawer({ onClose }: { onClose: () => void }) {
  const [runs, setRuns] = useState<AuditRun[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    const load = () => fetch(`${API_BASE}/audit?limit=50`)
      .then(r => r.json())
      .then(setRuns)
      .catch(console.error);
    load();
    const interval = setInterval(load, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <>
      <div className="fixed inset-0 bg-black/20 z-40" onClick={onClose} />
      <div className="fixed right-0 top-0 h-full w-[480px] bg-white border-l z-50 flex flex-col shadow-xl" style={{ borderColor: 'rgba(0,0,0,0.07)' }}>

        {/* Header */}
        <div className="px-4 py-3 border-b flex items-center justify-between flex-shrink-0" style={{ borderColor: 'rgba(0,0,0,0.07)', background: '#F5F3EF' }}>
          <div className="flex items-center gap-2">
            <Layers size={14} style={{ color: '#FE5E0A' }} />
            <span className="text-sm font-semibold text-stone-800">Audit Log</span>
            <span className="text-xs text-stone-400 font-mono">({runs.length} runs)</span>
          </div>
          <button onClick={onClose} className="text-stone-400 hover:text-stone-700 transition-colors">
            <X size={16} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto flex flex-col min-h-0">
          {runs.length === 0 ? (
            <div className="p-8 text-center text-stone-400 text-xs font-mono">No runs yet. Send a query to begin.</div>
          ) : !selectedId ? (
            <div className="flex-1">
              {runs.map(run => (
                <RunRow
                  key={run.id}
                  run={run}
                  isSelected={selectedId === run.id}
                  onSelect={() => setSelectedId(run.id)}
                />
              ))}
            </div>
          ) : (
            <>
              <button
                onClick={() => setSelectedId(null)}
                className="px-4 py-2 text-xs text-stone-500 hover:text-stone-800 text-left flex items-center gap-1 border-b flex-shrink-0 hover:bg-stone-50 transition-colors"
                style={{ borderColor: 'rgba(0,0,0,0.06)' }}
              >
                ← Back to log
              </button>
              <div className="flex-1 overflow-y-auto">
                <RunDetail runId={selectedId} />
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}
