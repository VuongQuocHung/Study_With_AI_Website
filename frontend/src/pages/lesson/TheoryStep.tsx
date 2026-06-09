import { useState, useEffect, useRef } from 'react';
import { Card, Button } from '../../components/ui';
import type { TheorySection, TheoryBlock } from '../../data/lessonData';
import { ArrowRight, Lightbulb, Pin } from 'lucide-react';

// ── Render a single content block ──
function BlockRenderer({ block }: { block: TheoryBlock }) {
  switch (block.type) {
    case 'heading':
      return <h3 className="text-lg font-bold text-text-primary mt-6 mb-2">{block.text}</h3>;
    case 'paragraph':
      return <p className="text-sm text-text-secondary leading-relaxed mb-3">{block.text}</p>;
    case 'list':
      return (
        <ul className="mb-4 space-y-1.5 pl-1">
          {block.items.map((item, i) => (
            <li key={i} className="flex items-start gap-2 text-sm text-text-secondary">
              <span className="mt-1.5 h-1.5 w-1.5 flex-shrink-0 rounded-full bg-primary/60" />
              <span className="leading-relaxed">{item}</span>
            </li>
          ))}
        </ul>
      );
    case 'code':
      return (
        <div className="mb-4 rounded-xl overflow-hidden border border-gray-700">
          <div className="flex items-center gap-2 bg-gray-800 px-4 py-2">
            <span className="h-2.5 w-2.5 rounded-full bg-red-400" />
            <span className="h-2.5 w-2.5 rounded-full bg-yellow-400" />
            <span className="h-2.5 w-2.5 rounded-full bg-green-400" />
            <span className="ml-2 text-[10px] font-medium text-gray-400 uppercase">{block.language}</span>
          </div>
          <pre className="bg-gray-900 p-4 overflow-x-auto text-sm leading-relaxed">
            <code className="text-green-300 font-mono whitespace-pre">{block.code}</code>
          </pre>
        </div>
      );
    case 'note':
      return block.variant === 'tip' ? (
        <div className="mb-4 flex gap-3 rounded-xl border border-warning/20 bg-warning/5 p-4">
          <Lightbulb className="h-5 w-5 text-warning flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-xs font-bold text-warning mb-1">💡 Lưu ý quan trọng</p>
            <p className="text-sm text-text-secondary leading-relaxed">{block.text}</p>
          </div>
        </div>
      ) : (
        <div className="mb-4 flex gap-3 rounded-xl border border-info/20 bg-info/5 p-4">
          <Pin className="h-5 w-5 text-info flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-xs font-bold text-info mb-1">📌 Ví dụ thực tế</p>
            <p className="text-sm text-text-secondary leading-relaxed">{block.text}</p>
          </div>
        </div>
      );
    default:
      return null;
  }
}

// ── Sidebar TOC ──
function TheoryTOC({ sections, activeId }: { sections: TheorySection[]; activeId: string | null }) {
  function scrollTo(id: string) {
    document.getElementById(`section-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  return (
    <aside className="hidden xl:block w-[200px] flex-shrink-0">
      <div className="sticky top-24">
        <Card padding="sm">
          <p className="text-[10px] font-bold uppercase tracking-wider text-text-secondary mb-2 px-2">Mục lục</p>
          <nav className="space-y-0.5">
            {sections.map((s) => (
              <button
                key={s.id}
                onClick={() => scrollTo(s.id)}
                className={`w-full text-left rounded-md px-2 py-1.5 text-xs transition-colors ${
                  activeId === s.id
                    ? 'bg-primary/10 text-primary font-semibold'
                    : 'text-text-secondary hover:bg-gray-50 hover:text-text-primary'
                }`}
              >
                {s.title}
              </button>
            ))}
          </nav>
        </Card>
      </div>
    </aside>
  );
}

// ── Main ──
interface Props {
  sections: TheorySection[];
  onNext: () => void;
}

export default function TheoryStep({ sections, onNext }: Props) {
  const [activeId, setActiveId] = useState<string | null>(sections[0]?.id ?? null);
  const observerRef = useRef<IntersectionObserver | null>(null);

  useEffect(() => {
    observerRef.current = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible.length) {
          const id = visible[0].target.getAttribute('data-section-id');
          if (id) setActiveId(id);
        }
      },
      { threshold: 0.2, rootMargin: '-80px 0px -60% 0px' }
    );
    const timer = setTimeout(() => {
      document.querySelectorAll('[data-section-id]').forEach((el) => observerRef.current?.observe(el));
    }, 100);
    return () => { clearTimeout(timer); observerRef.current?.disconnect(); };
  }, [sections]);

  return (
    <div className="flex gap-6">
      <div className="flex-1 min-w-0">
        <Card padding="lg">
          {sections.map((section) => (
            <div key={section.id} id={`section-${section.id}`} data-section-id={section.id} style={{ scrollMarginTop: '100px' }}>
              <h2 className="text-xl font-bold text-text-primary mb-3 mt-8 first:mt-0">{section.title}</h2>
              {section.content.map((block, i) => (
                <BlockRenderer key={i} block={block} />
              ))}
            </div>
          ))}

          <div className="mt-10 pt-6 border-t border-border flex justify-end">
            <Button size="lg" onClick={onNext} icon={<ArrowRight className="h-5 w-5" />}>
              Tôi đã hiểu → Chuyển sang Flashcard
            </Button>
          </div>
        </Card>
      </div>
      <TheoryTOC sections={sections} activeId={activeId} />
    </div>
  );
}
