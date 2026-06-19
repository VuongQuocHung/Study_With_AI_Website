import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

// ============================================================
// Markdown — render nội dung do LLM sinh ra (chat, lesson theory...)
// ============================================================
// variant 'chat': cỡ chữ nhỏ gọn cho bong bóng chat (ChatbotWidget).
// variant 'article': cỡ chữ lớn hơn, đọc thoải mái cho trang lý thuyết
// (TheoryStep) — cùng một bộ rule parse markdown, chỉ khác kích thước.

interface MarkdownProps {
  text: string;
  variant?: 'chat' | 'article';
}

export default function Markdown({ text, variant = 'chat' }: MarkdownProps) {
  const isArticle = variant === 'article';

  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        p: ({ children }) => (
          <p className={isArticle ? 'mb-3 leading-relaxed last:mb-0' : 'mb-2 last:mb-0'}>{children}</p>
        ),
        h1: ({ children }) => (
          <h1 className={isArticle ? 'mb-3 mt-6 text-2xl font-bold first:mt-0' : 'mb-1.5 mt-2 text-[15px] font-bold first:mt-0'}>
            {children}
          </h1>
        ),
        h2: ({ children }) => (
          <h2 className={isArticle ? 'mb-2.5 mt-5 text-xl font-bold first:mt-0' : 'mb-1.5 mt-2 text-sm font-bold first:mt-0'}>
            {children}
          </h2>
        ),
        h3: ({ children }) => (
          <h3 className={isArticle ? 'mb-2 mt-4 text-lg font-semibold first:mt-0' : 'mb-1 mt-2 text-sm font-semibold first:mt-0'}>
            {children}
          </h3>
        ),
        ul: ({ children }) => (
          <ul className={isArticle ? 'mb-3 ml-5 list-disc space-y-1.5 last:mb-0' : 'mb-2 ml-4 list-disc space-y-0.5 last:mb-0'}>
            {children}
          </ul>
        ),
        ol: ({ children }) => (
          <ol className={isArticle ? 'mb-3 ml-5 list-decimal space-y-1.5 last:mb-0' : 'mb-2 ml-4 list-decimal space-y-0.5 last:mb-0'}>
            {children}
          </ol>
        ),
        li: ({ children }) => <li className="leading-relaxed">{children}</li>,
        strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
        em: ({ children }) => <em className="italic">{children}</em>,
        a: ({ href, children }) => (
          <a href={href} target="_blank" rel="noopener noreferrer" className="text-primary underline">
            {children}
          </a>
        ),
        blockquote: ({ children }) => (
          <blockquote className="my-2 border-l-2 border-border pl-3 text-text-secondary italic">{children}</blockquote>
        ),
        code: ({ className, children }) => {
          const isBlock = Boolean(className); // code blocks get a language className, inline code doesn't
          if (!isBlock) {
            return <code className="rounded bg-gray-100 px-1 py-0.5 font-mono text-[12px] text-pink-700">{children}</code>;
          }
          return <code className="font-mono">{children}</code>;
        },
        pre: ({ children }) => (
          <pre className="my-3 overflow-x-auto rounded-lg bg-gray-800 p-3 text-xs text-green-300 whitespace-pre-wrap">
            {children}
          </pre>
        ),
        table: ({ children }) => (
          <div className="my-3 overflow-x-auto">
            <table className="w-full border-collapse text-xs">{children}</table>
          </div>
        ),
        th: ({ children }) => <th className="border border-border bg-gray-50 px-2 py-1 text-left font-semibold">{children}</th>,
        td: ({ children }) => <td className="border border-border px-2 py-1">{children}</td>,
      }}
    >
      {text}
    </ReactMarkdown>
  );
}
