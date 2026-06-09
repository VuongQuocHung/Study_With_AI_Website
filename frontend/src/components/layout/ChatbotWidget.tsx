import React, { useState, useRef, useEffect, useCallback } from 'react';
import { MessageCircle, X, Minus, Send, Sparkles } from 'lucide-react';

// ============================================================
// Types
// ============================================================
interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number; // epoch ms
}

// ============================================================
// Constants
// ============================================================
const STORAGE_KEY = 'chatbot_messages';
const MAX_CHARS = 500;
const API_URL = 'https://api.anthropic.com/v1/messages';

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

const SYSTEM_PROMPT = `Bạn là trợ lý học tập cho sinh viên CNTT Việt Nam. Quy tắc:
- Giải thích ngắn gọn, rõ ràng, dùng ví dụ thực tế
- Hỗ trợ tiếng Việt là chính
- Trả lời tối đa 200 từ cho mỗi câu hỏi
- Dùng emoji phù hợp để tạo sự thân thiện
- Nếu có code, dùng markdown code block`;

// ============================================================
// Helpers
// ============================================================
function loadMessages(): Message[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Message[];
      if (parsed.length > 0) return parsed;
    }
  } catch { /* ignore */ }
  return [WELCOME_MSG];
}

function saveMessages(msgs: Message[]) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(msgs.slice(-50))); // keep last 50
  } catch { /* ignore */ }
}

function formatTime(ts: number): string {
  const d = new Date(ts);
  return d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
}

// Simple markdown-ish rendering: code blocks + bold + line breaks
function renderContent(text: string): React.ReactNode {
  const parts = text.split(/(```[\s\S]*?```)/g);
  return parts.map((part, i) => {
    if (part.startsWith('```') && part.endsWith('```')) {
      const code = part.slice(3, -3).replace(/^\w+\n/, ''); // strip language tag
      return (
        <pre key={i} className="my-2 rounded-lg bg-gray-800 p-2.5 text-xs text-green-300 font-mono overflow-x-auto whitespace-pre-wrap">
          {code}
        </pre>
      );
    }
    // Bold
    const boldParts = part.split(/(\*\*[^*]+\*\*)/g);
    return (
      <span key={i}>
        {boldParts.map((bp, j) => {
          if (bp.startsWith('**') && bp.endsWith('**')) {
            return <strong key={j} className="font-semibold">{bp.slice(2, -2)}</strong>;
          }
          // Line breaks
          return bp.split('\n').map((line, k, arr) => (
            <React.Fragment key={`${j}-${k}`}>
              {line}
              {k < arr.length - 1 && <br />}
            </React.Fragment>
          ));
        })}
      </span>
    );
  });
}

// ============================================================
// Component
// ============================================================
const ChatbotWidget: React.FC = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [isMinimized, setIsMinimized] = useState(false);
  const [messages, setMessages] = useState<Message[]>(loadMessages);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  // ── Persist messages ──
  useEffect(() => { saveMessages(messages); }, [messages]);

  // ── Scroll to bottom ──
  const scrollToBottom = useCallback(() => {
    requestAnimationFrame(() => {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    });
  }, []);

  useEffect(() => { scrollToBottom(); }, [messages, isStreaming, scrollToBottom]);

  // ── Focus input on open ──
  useEffect(() => {
    if (isOpen && !isMinimized) {
      setTimeout(() => textareaRef.current?.focus(), 300);
    }
  }, [isOpen, isMinimized]);

  // ── Clear unread when opening ──
  useEffect(() => {
    if (isOpen) setUnreadCount(0);
  }, [isOpen]);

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

    const updatedMessages = [...messages, userMsg];
    setMessages(updatedMessages);
    setInput('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';

    // Build API messages (last 10 for context window)
    const apiMessages = updatedMessages
      .filter((m) => m.id !== 'welcome')
      .slice(-10)
      .map((m) => ({ role: m.role, content: m.content }));

    setIsStreaming(true);
    const assistantId = `a-${Date.now()}`;

    try {
      abortRef.current = new AbortController();

      const apiKey = import.meta.env.VITE_ANTHROPIC_API_KEY;

      if (!apiKey) {
        // Fallback: simulated response when no API key
        await simulateFallback(assistantId, text);
        return;
      }

      const res = await fetch(API_URL, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-api-key': apiKey,
          'anthropic-version': '2023-06-01',
          'anthropic-dangerous-direct-browser-access': 'true',
        },
        body: JSON.stringify({
          model: 'claude-sonnet-4-20250514',
          max_tokens: 512,
          system: SYSTEM_PROMPT,
          stream: true,
          messages: apiMessages,
        }),
        signal: abortRef.current.signal,
      });

      if (!res.ok) {
        throw new Error(`API error: ${res.status}`);
      }

      // Stream SSE
      const reader = res.body?.getReader();
      if (!reader) throw new Error('No reader');

      const decoder = new TextDecoder();
      let accumulated = '';

      // Add empty assistant message
      setMessages((prev) => [...prev, { id: assistantId, role: 'assistant', content: '', timestamp: Date.now() }]);

      let buffer = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const data = line.slice(6);
          if (data === '[DONE]') continue;

          try {
            const parsed = JSON.parse(data);
            if (parsed.type === 'content_block_delta' && parsed.delta?.text) {
              accumulated += parsed.delta.text;
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, content: accumulated } : m))
              );
            }
          } catch { /* skip malformed */ }
        }
      }

      if (!isOpen) setUnreadCount((c) => c + 1);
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

  // Simulated fallback when no API key is configured
  async function simulateFallback(id: string, userText: string) {
    const lower = userText.toLowerCase();
    let response = 'Mình đã ghi nhận câu hỏi của bạn. Hãy cho mình biết thêm chi tiết nhé! 💡';

    if (lower.includes('join'))
      response = '**SQL JOIN** dùng để kết hợp dữ liệu từ 2+ bảng:\n\n• **INNER JOIN**: Chỉ lấy hàng khớp cả 2 bảng\n• **LEFT JOIN**: Giữ tất cả bảng trái + khớp bảng phải\n• **RIGHT JOIN**: Ngược lại LEFT JOIN\n\n```sql\nSELECT s.name, c.title\nFROM students s\nINNER JOIN courses c ON s.course_id = c.id;\n```\n\nBạn muốn tìm hiểu thêm phần nào? 🤔';
    else if (lower.includes('index'))
      response = '**Index** giúp truy vấn nhanh hơn bằng cách tạo cấu trúc tìm kiếm:\n\n```sql\nCREATE INDEX idx_email ON users(email);\n```\n\n• Không có Index: quét toàn bộ O(n) 🐌\n• Có Index: tra cứu O(log n) ⚡\n\n💡 **Lưu ý**: Chỉ tạo index cho cột hay dùng trong WHERE/JOIN!';
    else if (lower.includes('dbms') || lower.includes('ôn tập'))
      response = '📚 **Ôn tập nhanh DBMS**:\n\n1. **ACID**: Atomicity, Consistency, Isolation, Durability\n2. **Chuẩn hóa**: 1NF → 2NF → 3NF (loại bỏ dư thừa)\n3. **SQL**: DDL (CREATE), DML (SELECT, INSERT), DCL (GRANT)\n4. **Transaction**: Đảm bảo tính toàn vẹn dữ liệu\n\nBạn muốn đi sâu vào phần nào? 🎯';
    else if (lower.includes('xin chào') || lower.includes('hello'))
      response = 'Chào bạn! 👋 Mình có thể giúp bạn ôn tập bất kỳ chủ đề nào. Hãy hỏi mình nhé!';

    // Simulate streaming delay
    setMessages((prev) => [...prev, { id, role: 'assistant', content: '', timestamp: Date.now() }]);
    const words = response.split(' ');
    let acc = '';
    for (let i = 0; i < words.length; i++) {
      acc += (i > 0 ? ' ' : '') + words[i];
      const current = acc;
      setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, content: current } : m)));
      await new Promise((r) => setTimeout(r, 30));
    }
    if (!isOpen) setUnreadCount((c) => c + 1);
    setIsStreaming(false);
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
    setMessages([WELCOME_MSG]);
    localStorage.removeItem(STORAGE_KEY);
  }

  // ── Toggle ──
  function toggleOpen() {
    if (isOpen) {
      setIsOpen(false);
      setIsMinimized(false);
    } else {
      setIsOpen(true);
      setIsMinimized(false);
    }
  }

  const charCount = input.length;
  const showQuickPrompts = messages.length <= 2 && !isStreaming;

  return (
    <>
      {/* ═══════ Chat Panel ═══════ */}
      <div
        className={`fixed z-[9999] flex flex-col overflow-hidden border border-border bg-surface shadow-2xl transition-all duration-200 ease-out
          ${isMinimized ? 'h-[52px]' : ''}
          right-6 bottom-24 w-[380px] rounded-2xl
          ${isOpen
            ? 'pointer-events-auto opacity-100 sm:scale-100'
            : 'pointer-events-none opacity-0 sm:scale-95'
          }
          ${!isMinimized ? 'h-[520px]' : ''}
          max-sm:right-0 max-sm:left-0 max-sm:bottom-0 max-sm:w-full max-sm:rounded-b-none max-sm:rounded-t-2xl max-sm:border-b-0
          ${!isMinimized ? 'max-sm:h-[70vh]' : ''}
          ${isOpen ? 'max-sm:translate-y-0' : 'max-sm:translate-y-full'}
        `}
      >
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
              className="flex h-7 w-7 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/20 hover:text-white text-xs"
              title="Xóa hội thoại"
            >
              🗑️
            </button>
            <button
              onClick={() => setIsMinimized(!isMinimized)}
              className="flex h-7 w-7 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/20 hover:text-white"
              aria-label="Thu nhỏ"
            >
              <Minus className="h-4 w-4" />
            </button>
            <button
              onClick={() => { setIsOpen(false); setIsMinimized(false); }}
              className="flex h-7 w-7 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/20 hover:text-white"
              aria-label="Đóng"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* ── Messages (hidden when minimized) ── */}
        {!isMinimized && (
          <>
            <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-gray-50/50">
              {messages.map((msg) => (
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
                  <div className="max-w-[78%]">
                    <div
                      className={`rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                        msg.role === 'user'
                          ? 'rounded-tr-sm bg-primary text-white'
                          : 'rounded-tl-sm bg-white text-text-primary shadow-sm border border-border'
                      }`}
                    >
                      {msg.role === 'assistant' ? renderContent(msg.content) : msg.content}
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
        )}
      </div>

      {/* ═══════ FAB Button ═══════ */}
      <button
        onClick={toggleOpen}
        className={`fixed right-6 bottom-6 z-[9999] flex h-14 w-14 items-center justify-center rounded-full shadow-xl transition-all duration-200 hover:scale-105 active:scale-95 ${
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
