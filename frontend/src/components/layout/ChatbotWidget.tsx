import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  History,
  Maximize2,
  MessageCircle,
  MessageSquare,
  Minimize2,
  Plus,
  Send,
  Sparkles,
  SquarePen,
  X,
} from 'lucide-react';
import { getOrCreateStudentId } from '../../api/assessment';
import Markdown from '../ui/Markdown';

// ============================================================
// Types
// ============================================================
interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number; // epoch ms
}

interface ChatSession {
  session_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

interface HistoryMessage {
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

// ============================================================
// Constants
// ============================================================
const MAX_CHARS = 500;
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const ASK_URL = `${API_BASE}/api/v1/content/ask`;
const HISTORY_URL = `${API_BASE}/api/v1/content/history`;

const WELCOME_MSG: Message = {
  id: 'welcome',
  role: 'assistant',
  content: 'Xin chào! Tôi là Trợ lý AI học tập. Bạn cần giải thích kiến thức gì?',
  timestamp: Date.now(),
};

const QUICK_PROMPTS = [
  { label: '📖 Giải thích SQL JOIN', text: 'Hãy giải thích SQL JOIN cho tôi một cách dễ hiểu' },
  { label: '🔍 Ví dụ về Index', text: 'Cho tôi ví dụ thực tế về cách sử dụng Index trong cơ sở dữ liệu' },
  { label: '❓ Ôn tập nhanh DBMS', text: 'Giúp tôi ôn tập nhanh các khái niệm quan trọng của DBMS' },
];

// ============================================================
// Helpers
// ============================================================
function createSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `session-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function formatTime(ts: number): string {
  const d = new Date(ts);
  return d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
}

// Render nội dung Markdown của assistant — dùng component chung (xem components/ui/Markdown.tsx)
const MarkdownContent = React.memo(function MarkdownContent({ text }: { text: string }) {
  return <Markdown text={text} variant="chat" />;
});

// ============================================================
// Component
// ============================================================
const ChatbotWidget: React.FC = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const [messages, setMessages] = useState<Message[]>(() => [
    { ...WELCOME_MSG, timestamp: Date.now() },
  ]);
  const [sessionId, setSessionId] = useState<string>(() => createSessionId());
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [isHistoryLoading, setIsHistoryLoading] = useState(false);
  const [isSessionLoading, setIsSessionLoading] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  // ── Scroll to bottom ──
  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'smooth') => {
    requestAnimationFrame(() => {
      messagesEndRef.current?.scrollIntoView({ behavior });
    });
  }, []);

  useEffect(() => {
    scrollToBottom(isStreaming ? 'auto' : 'smooth');
  }, [messages, isStreaming, scrollToBottom]);

  // ── Focus input on open ──
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => textareaRef.current?.focus(), 300);
    }
  }, [isOpen]);

  // ── Clear unread when opening ──
  useEffect(() => {
    if (isOpen) setUnreadCount(0);
  }, [isOpen]);

  const loadSessions = useCallback(async () => {
    setIsHistoryLoading(true);
    try {
      const studentId = getOrCreateStudentId();
      const response = await fetch(
        `${HISTORY_URL}/${encodeURIComponent(studentId)}`,
      );
      if (!response.ok) throw new Error(`History API error: ${response.status}`);
      setSessions((await response.json()) as ChatSession[]);
    } catch (error) {
      console.error('Không tải được lịch sử chatbot:', error);
    } finally {
      setIsHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isExpanded) void loadSessions();
  }, [isExpanded, loadSessions]);

  async function handleSelectSession(selectedSessionId: string) {
    if (isStreaming || selectedSessionId === sessionId) return;

    setIsSessionLoading(true);
    try {
      const studentId = getOrCreateStudentId();
      const response = await fetch(
        `${HISTORY_URL}/${encodeURIComponent(studentId)}/${encodeURIComponent(selectedSessionId)}`,
      );
      if (!response.ok) throw new Error(`Session API error: ${response.status}`);
      const history = (await response.json()) as HistoryMessage[];
      setMessages(
        history.map((message, index) => ({
          id: `${selectedSessionId}-${index}`,
          role: message.role,
          content: message.content,
          timestamp: new Date(message.created_at).getTime(),
        })),
      );
      setSessionId(selectedSessionId);
    } catch (error) {
      console.error('Không tải được phiên chat:', error);
    } finally {
      setIsSessionLoading(false);
    }
  }

  // ── Auto-resize textarea ──
  function handleInputChange(e: React.ChangeEvent<HTMLTextAreaElement>) {
    const val = e.target.value;
    if (val.length <= MAX_CHARS) {
      setInput(val);
      // Auto-resize
      const ta = textareaRef.current;
      if (ta) {
        ta.style.height = 'auto';
        ta.style.height = Math.min(ta.scrollHeight, 80) + 'px';
      }
    }
  }

  // ── Send message ──
  async function handleSend() {
    const text = input.trim();
    if (!text || isStreaming) return;

    const userMsg: Message = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: Date.now(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';

    setIsStreaming(true);
    const assistantId = `a-${Date.now()}`;

    try {
      abortRef.current = new AbortController();

      const res = await fetch(ASK_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: text,
          student_id: getOrCreateStudentId(),
          session_id: sessionId,
        }),
        signal: abortRef.current.signal,
      });

      if (!res.ok) {
        throw new Error(`API error: ${res.status}`);
      }

      if (!res.body) {
        throw new Error('Streaming response body is empty');
      }

      setMessages((prev) => [
        ...prev,
        { id: assistantId, role: 'assistant', content: '', timestamp: Date.now() },
      ]);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let answer = '';
      let latestAnswer = '';
      let flushTimer: number | null = null;
      const flushAnswer = () => {
        flushTimer = null;
        const content = latestAnswer;
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantId ? { ...m, content } : m)),
        );
      };
      const scheduleFlush = () => {
        if (flushTimer !== null) return;
        flushTimer = window.setTimeout(flushAnswer, 60);
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        answer += decoder.decode(value, { stream: true });
        latestAnswer = answer;
        scheduleFlush();
      }

      answer += decoder.decode();
      if (!answer.trim()) {
        throw new Error('Empty answer stream');
      }

      latestAnswer = answer;
      if (flushTimer !== null) {
        window.clearTimeout(flushTimer);
      }
      flushAnswer();

      if (!isOpen) setUnreadCount((c) => c + 1);
      void loadSessions();
    } catch (err: unknown) {
      if (err instanceof Error && err.name === 'AbortError') return;
      // Error message
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== assistantId),
        { id: assistantId, role: 'assistant', content: 'Xin lỗi, có lỗi xảy ra. Thử lại nhé! 😔', timestamp: Date.now() },
      ]);
    } finally {
      setIsStreaming(false);
    }
  }

  // ── Key handler ──
  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  // ── Quick prompt ──
  function handleQuickPrompt(text: string) {
    setInput(text);
    setTimeout(() => textareaRef.current?.focus(), 50);
  }

  // ── Clear chat ──
  function handleClear() {
    abortRef.current?.abort();
    setMessages([{ ...WELCOME_MSG, timestamp: Date.now() }]);
    setSessionId(createSessionId());
    setInput('');
    setIsStreaming(false);
  }

  function toggleExpanded() {
    setIsExpanded((expanded) => !expanded);
    setIsOpen(true);
  }

  // ── Toggle ──
  function toggleOpen() {
    if (isOpen) {
      setIsOpen(false);
      setIsExpanded(false);
    } else {
      setIsOpen(true);
    }
  }

  const charCount = input.length;
  const showQuickPrompts = messages.length <= 2 && !isStreaming;

  return (
    <>
      {/* ═══════ Chat Panel ═══════ */}
      <div
        className={`fixed z-[9999] flex min-h-0 overflow-hidden border border-border bg-surface shadow-2xl transition-all duration-200 ease-out
          ${isOpen
            ? 'pointer-events-auto opacity-100 sm:scale-100'
            : 'pointer-events-none opacity-0 sm:scale-95'
          }
          ${isExpanded
            ? 'inset-0 h-dvh w-screen flex-row rounded-none sm:inset-6 sm:h-[calc(100vh-3rem)] sm:w-[calc(100vw-3rem)] sm:rounded-2xl'
            : `right-6 bottom-24 h-[520px] max-h-[calc(100dvh-7rem)] w-[380px] flex-col rounded-2xl
              max-sm:right-0 max-sm:left-0 max-sm:bottom-0 max-sm:w-full max-sm:rounded-b-none max-sm:rounded-t-2xl max-sm:border-b-0
              max-sm:h-[70dvh] max-sm:max-h-[calc(100dvh-1rem)]
              ${isOpen ? 'max-sm:translate-y-0' : 'max-sm:translate-y-full'}`
          }
        `}
      >
        {/* ── History sidebar (fullscreen only) ── */}
        {isExpanded && (
          <aside className="hidden min-h-0 w-72 flex-shrink-0 flex-col bg-[#171717] text-white md:flex">
            <div className="border-b border-white/10 p-3">
              <button
                onClick={handleClear}
                className="flex w-full items-center gap-2 rounded-xl border border-white/15 px-3 py-2.5 text-sm font-medium transition-colors hover:bg-white/10"
              >
                <Plus className="h-4 w-4" />
                Chat mới
              </button>
            </div>

            <div className="flex items-center gap-2 px-4 pb-2 pt-4 text-xs font-semibold uppercase tracking-wide text-white/45">
              <History className="h-3.5 w-3.5" />
              Lịch sử hội thoại
            </div>

            <div className="flex-1 overflow-y-auto px-2 pb-3">
              {isHistoryLoading && sessions.length === 0 ? (
                <p className="px-3 py-4 text-xs text-white/45">Đang tải lịch sử...</p>
              ) : sessions.length === 0 ? (
                <p className="px-3 py-4 text-xs leading-relaxed text-white/45">
                  Chưa có cuộc trò chuyện nào được lưu.
                </p>
              ) : (
                sessions.map((chatSession) => (
                  <button
                    key={chatSession.session_id}
                    onClick={() => void handleSelectSession(chatSession.session_id)}
                    className={`mb-1 flex w-full items-start gap-2.5 rounded-lg px-3 py-2.5 text-left transition-colors ${
                      chatSession.session_id === sessionId
                        ? 'bg-white/15 text-white'
                        : 'text-white/70 hover:bg-white/10 hover:text-white'
                    }`}
                  >
                    <MessageSquare className="mt-0.5 h-4 w-4 flex-shrink-0" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm">
                        {chatSession.title || 'Cuộc trò chuyện mới'}
                      </span>
                      <span className="mt-0.5 block text-[10px] text-white/35">
                        {new Date(chatSession.updated_at).toLocaleDateString('vi-VN')}
                        {' · '}{chatSession.message_count} tin nhắn
                      </span>
                    </span>
                  </button>
                ))
              )}
            </div>
          </aside>
        )}

        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        {/* ── Header ── */}
        <div className="flex items-center justify-between px-4 py-2.5 flex-shrink-0"
          style={{ background: 'linear-gradient(135deg, #7C3AED, #C8102E)' }}
        >
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-white/20 backdrop-blur-sm">
              <Sparkles className="h-4 w-4 text-white" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">Trợ lý AI</h3>
              <div className="flex items-center gap-1">
                <span className="h-1.5 w-1.5 rounded-full bg-green-400 animate-pulse" />
                <span className="text-[10px] text-white/80">● Online</span>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={handleClear}
              className="flex h-7 w-7 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/20 hover:text-white"
              aria-label="Bắt đầu phiên chat mới"
              title="Bắt đầu phiên chat mới"
            >
              <SquarePen className="h-4 w-4" />
            </button>
            <button
              onClick={toggleExpanded}
              className="flex h-7 w-7 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/20 hover:text-white"
              aria-label={isExpanded ? 'Thu nhỏ khung chat' : 'Phóng to khung chat'}
              title={isExpanded ? 'Thu nhỏ khung chat' : 'Phóng to khung chat'}
            >
              {isExpanded
                ? <Minimize2 className="h-4 w-4" />
                : <Maximize2 className="h-4 w-4" />}
            </button>
            <button
              onClick={() => { setIsOpen(false); setIsExpanded(false); }}
              className="flex h-7 w-7 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/20 hover:text-white"
              aria-label="Đóng"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* ── Messages ── */}
          <>
            <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-4 space-y-3 bg-gray-50/50 [touch-action:pan-y]">
              {isSessionLoading && (
                <div className="flex h-full items-center justify-center text-sm text-text-secondary">
                  Đang tải cuộc trò chuyện...
                </div>
              )}
              {!isSessionLoading && messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {msg.role === 'assistant' && (
                    <div className="mr-2 mt-1 flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full"
                      style={{ background: 'linear-gradient(135deg, #7C3AED, #C8102E)' }}
                    >
                      <Sparkles className="h-3 w-3 text-white" />
                    </div>
                  )}
                  <div className="min-w-0 max-w-[78%]">
                    <div
                      className={`break-words rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                        msg.role === 'user'
                          ? 'rounded-tr-sm bg-primary text-white'
                          : 'rounded-tl-sm bg-white text-text-primary shadow-sm border border-border'
                      }`}
                    >
                      {msg.role === 'assistant' ? (
                        isStreaming && msg === messages[messages.length - 1] ? (
                          <span className="whitespace-pre-wrap">{msg.content}</span>
                        ) : (
                          <MarkdownContent text={msg.content} />
                        )
                      ) : msg.content}
                      {/* Streaming cursor */}
                      {isStreaming && msg === messages[messages.length - 1] && msg.role === 'assistant' && (
                        <span className="inline-block w-1.5 h-4 bg-primary/60 ml-0.5 animate-pulse rounded-sm" />
                      )}
                    </div>
                    <p className={`mt-0.5 text-[10px] ${msg.role === 'user' ? 'text-right' : 'text-left'} text-text-secondary/60`}>
                      {formatTime(msg.timestamp)}
                    </p>
                  </div>
                </div>
              ))}

              {/* Typing indicator */}
              {isStreaming && messages[messages.length - 1]?.role === 'user' && (
                <div className="flex justify-start">
                  <div className="mr-2 mt-1 flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full"
                    style={{ background: 'linear-gradient(135deg, #7C3AED, #C8102E)' }}
                  >
                    <Sparkles className="h-3 w-3 text-white" />
                  </div>
                  <div className="rounded-2xl rounded-tl-sm bg-white px-4 py-3 shadow-sm border border-border">
                    <div className="flex items-center gap-1">
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-400 [animation-delay:0ms]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-400 [animation-delay:150ms]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-400 [animation-delay:300ms]" />
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* ── Quick prompts ── */}
            {showQuickPrompts && (
              <div className="flex gap-1.5 px-3 py-2 border-t border-border bg-white overflow-x-auto flex-shrink-0">
                {QUICK_PROMPTS.map((qp) => (
                  <button
                    key={qp.label}
                    onClick={() => handleQuickPrompt(qp.text)}
                    className="flex-shrink-0 rounded-full border border-border bg-gray-50 px-2.5 py-1 text-[11px] font-medium text-text-secondary transition-colors hover:bg-primary/5 hover:text-primary hover:border-primary/30"
                  >
                    {qp.label}
                  </button>
                ))}
              </div>
            )}

            {/* ── Input area ── */}
            <div className="border-t border-border bg-surface p-3 flex-shrink-0">
              <div className="flex items-end gap-2">
                <div className="flex-1 relative">
                  <textarea
                    ref={textareaRef}
                    value={input}
                    onChange={handleInputChange}
                    onKeyDown={handleKeyDown}
                    placeholder="Hỏi về kiến thức môn học..."
                    rows={1}
                    className="w-full resize-none rounded-xl border border-border bg-gray-50 px-3.5 py-2 text-sm text-text-primary placeholder-text-secondary outline-none transition-colors focus:border-primary focus:bg-surface focus:ring-1 focus:ring-primary/20"
                    style={{ maxHeight: '80px' }}
                  />
                  {charCount > 0 && (
                    <span className={`absolute right-2 bottom-1 text-[9px] ${charCount > MAX_CHARS * 0.9 ? 'text-danger' : 'text-text-secondary/50'}`}>
                      {charCount}/{MAX_CHARS}
                    </span>
                  )}
                </div>
                <button
                  onClick={handleSend}
                  disabled={!input.trim() || isStreaming}
                  className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-xl bg-primary text-white transition-all hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-40"
                  aria-label="Gửi"
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
            </div>
          </>
        </div>
      </div>

      {/* ═══════ FAB Button ═══════ */}
      <button
        onClick={toggleOpen}
        className={`fixed right-6 bottom-6 z-[9999] h-14 w-14 items-center justify-center rounded-full shadow-xl transition-all duration-200 hover:scale-105 active:scale-95 ${isExpanded ? 'hidden' : 'flex'} ${
          isOpen
            ? 'bg-gray-700 text-white hover:bg-gray-800'
            : 'bg-primary text-white hover:bg-primary-dark'
        }`}
        aria-label={isOpen ? 'Đóng trợ lý AI' : 'Mở trợ lý AI'}
      >
        {isOpen ? <X className="h-6 w-6" /> : <MessageCircle className="h-6 w-6" />}

        {/* Unread badge */}
        {!isOpen && unreadCount > 0 && (
          <span className="absolute -right-1 -top-1 flex h-5 w-5 items-center justify-center rounded-full bg-danger text-[10px] font-bold text-white ring-2 ring-white animate-bounce">
            {unreadCount}
          </span>
        )}
      </button>
    </>
  );
};

export default ChatbotWidget;
