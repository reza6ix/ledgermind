import React, { useState, useEffect, useRef } from 'react';
import { X, Upload, Trash2, FileText, File, RefreshCw, Save, CheckCircle, AlertCircle } from 'lucide-react';

const API_BASE = '/api';

interface Household {
  id: string;
  name: string;
  aum: number;
  last_meeting_date: string;
  account_types: string[];
}

interface HouseholdDetail extends Household {
  age?: number;
  spouse?: string;
  dependents?: number;
  employer?: string;
  address?: string;
  risk_tolerance?: string;
  portfolio?: { stocks: number; bonds: number; cash: number };
  target_withdrawal_rate?: number;
}

interface Document {
  filename: string;
  type: string;
  extension: string;
  size_kb: number;
  modified: string;
}

function docIcon(ext: string) {
  if (ext === 'pdf') return <File size={13} className="text-orange-500" />;
  if (ext === 'md') return <FileText size={13} className="text-green-600" />;
  return <FileText size={13} className="text-gray-400" />;
}

function relDate(iso: string) {
  const d = new Date(iso);
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

interface Props {
  household: Household;
  onClose: () => void;
  onUpdated: (h: Household) => void;
}

export function DataPanel({ household, onClose, onUpdated }: Props) {
  const [detail, setDetail] = useState<HouseholdDetail | null>(null);
  const [docs, setDocs] = useState<Document[]>([]);
  const [form, setForm] = useState<Partial<HouseholdDetail>>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [deleting, setDeleting] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  // Load detail + documents
  const load = async () => {
    const [detailRes, docsRes] = await Promise.all([
      fetch(`${API_BASE}/households/${household.id}`).then(r => r.json()),
      fetch(`${API_BASE}/households/${household.id}/documents`).then(r => r.json()),
    ]);
    setDetail(detailRes);
    setForm(detailRes);
    setDocs(docsRes);
  };

  useEffect(() => { load(); }, [household.id]);

  const handleChange = (field: string, value: unknown) => {
    setForm(prev => ({ ...prev, [field]: value }));
    setSaved(false);
  };

  const handlePortfolioChange = (key: string, raw: string) => {
    const val = parseFloat(raw) / 100;
    setForm(prev => {
      const existing = prev.portfolio || { stocks: 0, bonds: 0, cash: 0 };
      return {
        ...prev,
        portfolio: { ...existing, [key]: isNaN(val) ? 0 : val }
      };
    });
    setSaved(false);
  };

  const save = async () => {
    setSaving(true);
    try {
      const res = await fetch(`${API_BASE}/households/${household.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      });
      const data = await res.json();
      setDetail(data.record);
      setSaved(true);
      // Notify parent so sidebar refreshes
      onUpdated({
        ...household,
        name: data.record.name,
        aum: data.record.aum,
        last_meeting_date: data.record.last_meeting_date,
        account_types: data.record.account_types,
      });
      setTimeout(() => setSaved(false), 2500);
    } finally {
      setSaving(false);
    }
  };

  const uploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadError('');
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch(`${API_BASE}/households/${household.id}/documents`, {
        method: 'POST',
        body: fd,
      });
      if (!res.ok) {
        const err = await res.json();
        setUploadError(err.detail || 'Upload failed');
      } else {
        await load();
      }
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const deleteDoc = async (filename: string) => {
    setDeleting(filename);
    try {
      await fetch(`${API_BASE}/households/${household.id}/documents/${encodeURIComponent(filename)}`, {
        method: 'DELETE',
      });
      await load();
    } finally {
      setDeleting(null);
    }
  };

  const portfolio = (form.portfolio as Record<string, number>) || {};
  const pctStocks = Math.round((portfolio.stocks ?? 0) * 100);
  const pctBonds = Math.round((portfolio.bonds ?? 0) * 100);
  const pctCash = Math.round((portfolio.cash ?? 0) * 100);

  return (
    <>
      <div className="fixed inset-0 bg-black/20 z-40" onClick={onClose} />
      <div className="fixed right-0 top-0 h-full w-[440px] bg-white border-l border-gray-200 z-50 flex flex-col shadow-xl">
        {/* Header */}
        <div className="px-4 py-3 border-b border-gray-200 flex items-center justify-between flex-shrink-0">
          <div>
            <div className="text-sm font-semibold text-gray-800">{household.name}</div>
            <div className="text-xs text-gray-400 font-mono">{household.id} · Manage Data</div>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-700"><X size={16} /></button>
        </div>

        <div className="flex-1 overflow-y-auto">
          {/* ── Structured Fields ─────────────────────────────── */}
          <div className="px-4 pt-4 pb-3">
            <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Client Record</div>

            <div className="space-y-3">
              {/* Name */}
              <div>
                <label className="text-xs text-gray-500 block mb-1">Name</label>
                <input
                  type="text"
                  value={(form.name as string) || ''}
                  onChange={e => handleChange('name', e.target.value)}
                  className="w-full border border-gray-200 rounded px-2.5 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              {/* AUM */}
              <div>
                <label className="text-xs text-gray-500 block mb-1">AUM ($)</label>
                <input
                  type="number"
                  value={(form.aum as number) || ''}
                  onChange={e => handleChange('aum', parseFloat(e.target.value) || 0)}
                  className="w-full border border-gray-200 rounded px-2.5 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono"
                />
              </div>

              {/* Last meeting date */}
              <div>
                <label className="text-xs text-gray-500 block mb-1">Last Meeting Date</label>
                <input
                  type="date"
                  value={(form.last_meeting_date as string) || ''}
                  onChange={e => handleChange('last_meeting_date', e.target.value)}
                  className="w-full border border-gray-200 rounded px-2.5 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              {/* Risk tolerance */}
              <div>
                <label className="text-xs text-gray-500 block mb-1">Risk Tolerance</label>
                <select
                  value={(form.risk_tolerance as string) || 'Moderate'}
                  onChange={e => handleChange('risk_tolerance', e.target.value)}
                  className="w-full border border-gray-200 rounded px-2.5 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 bg-white"
                >
                  <option>Conservative</option>
                  <option>Moderate</option>
                  <option>Aggressive</option>
                </select>
              </div>

              {/* Portfolio allocation */}
              <div>
                <label className="text-xs text-gray-500 block mb-2">Portfolio Allocation</label>
                <div className="grid grid-cols-3 gap-2">
                  {[['Stocks', 'stocks', pctStocks], ['Bonds', 'bonds', pctBonds], ['Cash', 'cash', pctCash]].map(
                    ([label, key, val]) => (
                      <div key={key as string}>
                        <div className="text-xs text-gray-400 mb-1">{label}</div>
                        <div className="flex items-center gap-1">
                          <input
                            type="number"
                            min={0} max={100}
                            value={val as number}
                            onChange={e => handlePortfolioChange(key as string, e.target.value)}
                            className="w-full border border-gray-200 rounded px-2 py-1 text-xs font-mono focus:outline-none focus:ring-1 focus:ring-blue-500"
                          />
                          <span className="text-xs text-gray-400">%</span>
                        </div>
                      </div>
                    )
                  )}
                </div>
                {pctStocks + pctBonds + pctCash !== 100 && (
                  <div className="text-xs text-amber-600 mt-1 flex items-center gap-1">
                    <AlertCircle size={11} /> Allocations sum to {pctStocks + pctBonds + pctCash}% (should be 100%)
                  </div>
                )}
              </div>

              {/* Withdrawal rate */}
              <div>
                <label className="text-xs text-gray-500 block mb-1">Target Withdrawal Rate (%)</label>
                <input
                  type="number"
                  step="0.1"
                  value={Math.round(((form.target_withdrawal_rate as number) || 0) * 1000) / 10}
                  onChange={e => handleChange('target_withdrawal_rate', parseFloat(e.target.value) / 100 || 0)}
                  className="w-full border border-gray-200 rounded px-2.5 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono"
                />
              </div>
            </div>

            {/* Save button */}
            <button
              onClick={save}
              disabled={saving}
              className={`mt-4 w-full flex items-center justify-center gap-2 px-4 py-2 rounded text-sm font-medium transition-colors ${
                saved
                  ? 'bg-green-50 text-green-700 border border-green-200'
                  : 'bg-[#2563EB] text-white hover:bg-blue-700 disabled:opacity-50'
              }`}
            >
              {saved ? (
                <><CheckCircle size={14} /> Saved</>
              ) : saving ? (
                <><RefreshCw size={14} className="animate-spin" /> Saving…</>
              ) : (
                <><Save size={14} /> Save Changes</>
              )}
            </button>
            <p className="text-xs text-gray-400 mt-1.5 text-center">
              Structured fields take effect immediately. Agent reads JSON live.
            </p>
          </div>

          <div className="border-t border-gray-100" />

          {/* ── Documents ─────────────────────────────────────── */}
          <div className="px-4 pt-4 pb-6">
            <div className="flex items-center justify-between mb-3">
              <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Documents ({docs.length})</div>
              <button
                onClick={() => fileRef.current?.click()}
                disabled={uploading}
                className="flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium bg-gray-100 text-gray-700 hover:bg-gray-200 disabled:opacity-50 transition-colors"
              >
                {uploading ? <RefreshCw size={11} className="animate-spin" /> : <Upload size={11} />}
                {uploading ? 'Uploading…' : 'Upload file'}
              </button>
              <input ref={fileRef} type="file" accept=".pdf,.md,.txt" className="hidden" onChange={uploadFile} />
            </div>

            {uploadError && (
              <div className="text-xs text-red-600 bg-red-50 rounded px-2.5 py-1.5 mb-2 flex items-center gap-1">
                <AlertCircle size={11} /> {uploadError}
              </div>
            )}

            <div className="space-y-1">
              {docs.map(doc => (
                <div
                  key={doc.filename}
                  className="flex items-center gap-2.5 px-2.5 py-2 rounded hover:bg-gray-50 group"
                >
                  {docIcon(doc.extension)}
                  <div className="flex-1 min-w-0">
                    <div className="text-xs font-mono text-gray-700 truncate">{doc.filename}</div>
                    <div className="text-xs text-gray-400">{doc.size_kb} KB · {relDate(doc.modified)}</div>
                  </div>
                  {doc.filename !== 'contact_record.json' && (
                    <button
                      onClick={() => deleteDoc(doc.filename)}
                      disabled={deleting === doc.filename}
                      className="opacity-0 group-hover:opacity-100 text-gray-300 hover:text-red-500 transition-all"
                      title="Delete document"
                    >
                      {deleting === doc.filename
                        ? <RefreshCw size={12} className="animate-spin" />
                        : <Trash2 size={12} />
                      }
                    </button>
                  )}
                </div>
              ))}
            </div>

            <p className="text-xs text-gray-400 mt-3 leading-relaxed">
              Upload a PDF statement, meeting note (.md), or any document.
              Files are indexed immediately and become searchable by the agent.
            </p>
          </div>
        </div>
      </div>
    </>
  );
}
