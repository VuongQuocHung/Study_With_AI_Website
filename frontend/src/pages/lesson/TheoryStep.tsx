import { Card, Button } from '../../components/ui';
import Markdown from '../../components/ui/Markdown';
import { ArrowRight } from 'lucide-react';

// ── Main ──
interface Props {
  content: string; // Markdown do AI sinh (study_notes)
  onNext: () => void;
}

export default function TheoryStep({ content, onNext }: Props) {
  return (
    <Card padding="lg">
      <Markdown text={content} variant="article" />

      <div className="mt-10 pt-6 border-t border-border flex justify-end">
        <Button size="lg" onClick={onNext} icon={<ArrowRight className="h-5 w-5" />}>
          Tôi đã hiểu → Chuyển sang Flashcard
        </Button>
      </div>
    </Card>
  );
}
