import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { User, Bot, FileText, Code, ChevronDown, ChevronRight, Activity, Users } from 'lucide-react';

const API_BASE = "http://localhost:8000";

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

interface Client {
  id: string;
  name: string;
  aum: string;
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [clients, setClients] = useState<Client[]>([]);
  const [loading, setLoading] = useState(false);
  const [audit, setAudit] = useState<any[]>([]);
  
  useEffect(() => {
    fetchClients();
    fetchAudit();
  }, []);

  const fetchClients = async () => {
    try {
      const res = await axios.get(`${API_BASE}/clients`);
      const clientList = res.data.clients.map((c: string) => {
        const parts = c.split(", ");
        return {
          id: parts[0].split(": ")[1],
          name: parts[1].split(": ")[1],
          aum: parts[2].split(": ")[1]
        };
      });
      setClients(clientList);
    } catch (e) { console.error(e); }
  };

  const fetchAudit = async () => {
    try {
      const res = await axios.get(`${API_BASE}/audit`);
      setAudit(res.data);
    } catch (e) { console.error(e); }
  };

  const sendMessage = async () => {
    if (!input.trim()) return;
    
    const userMsg: Message = { role: 'user', content: input, timestamp: new Date().toISOString() };
    setMessages(prev => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await axios.post(`${API_BASE}/chat`, { query: input }, { responseType: 'text' });
      const assistantMsg: Message = { role: 'assistant', content: res.data, timestamp: new Date().toISOString() };
      setMessages(prev => [...prev, assistantMsg]);
      fetchAudit();
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-white text-gray-900 font-sans">
      {/* Sidebar: Client List */}
      <div className="w-60 border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200 bg-gray-50">
          <h1 className="text-sm font-bold tracking-tight uppercase">LedgerMind</h1>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          <div className="flex items-center gap-2 px-2 py-1 text-xs font-semibold text-gray-500 uppercase mb-2">
            <Users size={14} /> Households
          </div>
          {clients.map(c => (
            <div key={c.id} className="p-2 hover:bg-gray-100 rounded cursor-pointer transition-colors border-b border-gray-50 last:border-0">
              <div className="text-sm font-medium">{c.name}</div>
              <div className="text-xs text-gray-500 font-mono">{c.aum}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-gray-400">
              <Activity size={48} className="mb-4 opacity-20" />
              <p className="text-sm">Ask a question about your client book.</p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`flex gap-4 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-2xl p-4 rounded-lg ${m.role === 'user' ? 'bg-blue-600 text-white' : 'bg-gray-50 border border-gray-200'}`}>
                <div className="flex items-center gap-2 mb-2 opacity-70">
                  {m.role === 'user' ? <User size={14} /> : <Bot size={14} />}
                  <span className="text-xs font-mono uppercase tracking-widest">{m.role}</span>
                </div>
                <div className="text-sm leading-relaxed whitespace-pre-wrap">
                  {m.content}
                </div>
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div className="bg-gray-50 border border-gray-200 p-4 rounded-lg animate-pulse">
                <div className="h-4 w-24 bg-gray-200 rounded"></div>
              </div>
            </div>
          )}
        </div>

        {/* Input area */}
        <div className="p-4 border-t border-gray-200">
          <div className="max-w-3xl mx-auto flex gap-2">
            <input 
              type="text" 
              className="flex-1 border border-gray-300 rounded px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 font-sans"
              placeholder="Ask LedgerMind..."
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && sendMessage()}
            />
            <button 
              onClick={sendMessage}
              className="bg-blue-600 text-white px-4 py-2 rounded text-sm font-semibold hover:bg-blue-700 transition-colors"
            >
              Send
            </button>
          </div>
        </div>
      </div>

      {/* Right: Audit Panel */}
      <div className="w-80 border-l border-gray-200 bg-gray-50 flex flex-col">
        <div className="p-4 border-b border-gray-200">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-tight text-gray-600">
            <Activity size={14} /> Run Inspector
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {audit.map(run => (
            <div key={run.id} className="p-3 bg-white border border-gray-200 rounded text-xs space-y-2 shadow-sm">
              <div className="font-bold text-gray-500">{new Date(run.timestamp).toLocaleTimeString()}</div>
              <div className="italic text-gray-600">"{run.query.slice(0, 50)}..."</div>
              <div className="flex justify-between items-center pt-2 border-t border-gray-100">
                <span className="text-blue-600 font-mono">{run.latency_ms.toFixed(0)}ms</span>
                <span className="bg-gray-100 px-1.5 py-0.5 rounded text-gray-500">{run.category}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
