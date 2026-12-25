import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Sparkles, Send, Trash2, ShieldCheck, Bot, User as UserIcon, Loader2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { apiRequest } from '../lib/api';
import { AssistantMessage } from '../lib/types';
import { useToast } from '../context/ToastContext';

interface StatusResponse {
  gemini_configured: boolean;
  model: string;
  ai_insights_enabled: boolean;
  suggested_prompts: string[];
  privacy_note: string;
}

/** Safe inline bold/code renderer without dangerouslySetInnerHTML */
function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={idx} className="font-semibold">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return <code key={idx} className="font-mono text-[12px] px-1 py-0.5 rounded bg-[var(--sw-surface-muted)]">{part.slice(1, -1)}</code>;
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return <em key={idx} className="italic opacity-90">{part.slice(1, -1)}</em>;
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function FormattedMessage({ content }: { content: string }) {
  const lines = content.split('\n');
  return (
    <div className="space-y-1.5 text-sm leading-relaxed">
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={i} className="h-1" />;
        if (trimmed.startsWith('- ') || trimmed.startsWith('• ')) {
          return (
            <div key={i} className="flex gap-2 pl-1">
              <span className="text-[var(--sw-accent)] font-bold">•</span>
              <span>{renderInline(trimmed.slice(2))}</span>
            </div>
          );
        }
        return <p key={i}>{renderInline(line)}</p>;
      })}
    </div>
  );
}

export function AssistantPage() {
  const { showToast } = useToast();
  const [status, setStatus] = useState<StatusResponse | null>(null);
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const loadData = useCallback(async () => {
    try {
      const [st, hist] = await Promise.all([
        apiRequest<StatusResponse>('/assistant/status'),
        apiRequest<AssistantMessage[]>('/assistant/history'),
      ]);
      setStatus(st);
      setMessages(hist);
    } catch (err: any) {
      showToast(err.message || 'Failed to load assistant.', 'error');
    }
  }, [showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const sendMessage = async (text: string) => {
    const clean = text.trim();
    if (!clean || sending) return;
    setInput('');
    setSending(true);
    try {
      const res = await apiRequest<{
        user_message: AssistantMessage;
        assistant_message: AssistantMessage;
      }>('/assistant/chat', {
        method: 'POST',
        body: JSON.stringify({ message: clean }),
      });
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
    } catch (err: any) {
      showToast(err.message || 'Could not get a reply.', 'error');
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleClear = async () => {
    if (!window.confirm('Clear your conversation history?')) return;
    try {
      await apiRequest('/assistant/history', { method: 'DELETE' });
      setMessages([]);
      showToast('Chat history cleared.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to clear history.', 'error');
    }
  };

  return (
    <Layout
      title="AI Financial Assistant"
      subtitle="Ask questions grounded strictly in your stored transaction database"
      actions={
        messages.length > 0 ? (
          <button onClick={handleClear} className="sw-btn-secondary text-xs">
            <Trash2 className="w-4 h-4" /> Clear Chat
          </button>
        ) : undefined
      }
    >
      <div className="space-y-4">
        {/* Status Banner */}
        <div className="sw-card p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${status?.gemini_configured ? 'bg-emerald-500' : 'bg-amber-500'}`} />
            <span className="font-semibold">
              {status?.gemini_configured
                ? `Google Gemini connected (${status.model})`
                : 'Local Analytics Mode (GEMINI_API_KEY not configured)'}
            </span>
          </div>
          <div className="flex items-center gap-1.5 text-[var(--sw-text-muted)]">
            <ShieldCheck className="w-3.5 h-3.5 text-[var(--sw-accent)] shrink-0" />
            <span>Read-only insights — cannot move money or cancel subscriptions.</span>
          </div>
        </div>

        {/* Chat Container */}
        <div className="sw-card flex flex-col h-[calc(100vh-260px)] min-h-[460px] overflow-hidden">
          <div className="flex-1 overflow-y-auto p-5 space-y-4">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center max-w-xl mx-auto py-6">
                <div className="w-12 h-12 rounded-2xl bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] flex items-center justify-center mb-4">
                  <Sparkles className="w-6 h-6" />
                </div>
                <h2 className="font-display text-lg font-bold">Ask anything about your spending</h2>
                <p className="text-xs text-[var(--sw-text-muted)] mt-1.5 max-w-md leading-relaxed">
                  {status?.privacy_note}
                </p>
                <div className="grid sm:grid-cols-2 gap-2.5 w-full mt-6">
                  {(status?.suggested_prompts || []).map((prompt) => (
                    <button
                      key={prompt}
                      onClick={() => sendMessage(prompt)}
                      className="text-left text-xs font-medium px-3.5 py-2.5 rounded-xl border border-[var(--sw-border)] bg-[var(--sw-surface-muted)]/60 hover:border-[var(--sw-accent)] hover:bg-[var(--sw-forest-soft)] transition-colors cursor-pointer"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <>
                {messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    {msg.role === 'assistant' && (
                      <div className="w-8 h-8 rounded-xl bg-[#143d2b] dark:bg-[#1e6b47] text-white flex items-center justify-center shrink-0 mt-0.5">
                        <Bot className="w-4 h-4" />
                      </div>
                    )}
                    <div
                      className={`max-w-[82%] rounded-2xl px-4 py-3 ${
                        msg.role === 'user'
                          ? 'bg-[#143d2b] dark:bg-[#1e6b47] text-white'
                          : 'bg-[var(--sw-surface-muted)] border border-[var(--sw-border)] text-[var(--sw-text)]'
                      }`}
                    >
                      <FormattedMessage content={msg.content} />
                      {msg.role === 'assistant' && (
                        <div className="mt-2 pt-1.5 border-t border-[var(--sw-border)]/70 text-[10px] text-[var(--sw-text-muted)]">
                          Source: {msg.provider === 'gemini' ? `Gemini (${msg.model_used})` : 'SpendWise Local Analytics Engine'}
                        </div>
                      )}
                    </div>
                    {msg.role === 'user' && (
                      <div className="w-8 h-8 rounded-xl bg-[var(--sw-surface-muted)] border border-[var(--sw-border)] flex items-center justify-center shrink-0 mt-0.5">
                        <UserIcon className="w-4 h-4 text-[var(--sw-text-secondary)]" />
                      </div>
                    )}
                  </div>
                ))}
                {sending && (
                  <div className="flex gap-3 items-center text-xs text-[var(--sw-text-muted)]">
                    <div className="w-8 h-8 rounded-xl bg-[#143d2b] text-white flex items-center justify-center">
                      <Loader2 className="w-4 h-4 animate-spin" />
                    </div>
                    <span>Analyzing your stored financial summary...</span>
                  </div>
                )}
                <div ref={endRef} />
              </>
            )}
          </div>

          {/* Quick Chips + Input */}
          <div className="border-t border-[var(--sw-border)] p-3.5 space-y-2.5 bg-[var(--sw-surface)]">
            {messages.length > 0 && status?.suggested_prompts && (
              <div className="flex gap-2 overflow-x-auto pb-1">
                {status.suggested_prompts.slice(0, 4).map((p) => (
                  <button
                    key={p}
                    onClick={() => sendMessage(p)}
                    className="text-[11px] whitespace-nowrap px-2.5 py-1 rounded-full border border-[var(--sw-border)] hover:border-[var(--sw-accent)] cursor-pointer text-[var(--sw-text-secondary)]"
                  >
                    {p}
                  </button>
                ))}
              </div>
            )}
            <form onSubmit={handleSubmit} className="flex gap-2">
              <input
                type="text"
                className="sw-input flex-1"
                placeholder="Ask e.g. 'Which category costs me the most?' or 'Predict next month'"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={sending || status?.ai_insights_enabled === false}
              />
              <button
                type="submit"
                disabled={sending || !input.trim() || status?.ai_insights_enabled === false}
                className="sw-btn-primary px-4"
              >
                <Send className="w-4 h-4" />
                <span className="hidden sm:inline">Ask</span>
              </button>
            </form>
          </div>
        </div>
      </div>
    </Layout>
  );
}
