import React from 'react';
import { Folder, ChevronUp, ChevronDown } from 'lucide-react';
import { Card } from './index';

// thư mục môn học có đóng/mở
interface CollapsibleFolderProps {
  title: string;
  subtitle: React.ReactNode;
  isExpanded: boolean;
  onToggle: () => void;
  children: React.ReactNode;
  className?: string;
  iconColorClass?: string;
  hoverBorderClass?: string;
}

export const CollapsibleFolder: React.FC<CollapsibleFolderProps> = ({
  title,
  subtitle,
  isExpanded,
  onToggle,
  children,
  className = '',
  iconColorClass = 'text-text-secondary',
  hoverBorderClass = 'hover:border-primary/20',
}) => {
  return (
    <div className={`mb-4 ${className}`}>
      <button
        onClick={onToggle}
        className="w-full text-left focus:outline-none transition-transform active:scale-[0.99]"
      >
        <Card
          padding="md"
          hover
          className={`flex items-center justify-between border-2 border-transparent ${hoverBorderClass} transition-all`}
        >
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gray-100 text-text-secondary">
              <Folder className={`h-5 w-5 ${iconColorClass}`} />
            </div>
            <div>
              <h2 className="text-base font-bold text-text-primary">{title}</h2>
              <div className="mt-0.5">
                {subtitle}
              </div>
            </div>
          </div>
          <div className="text-text-secondary">
            {isExpanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
          </div>
        </Card>
      </button>

      <div
        className={`transition-all duration-300 ease-in-out overflow-hidden ${isExpanded ? 'max-h-[5000px] opacity-100' : 'max-h-0 opacity-0'
          }`}
      >
        <div className="mt-2">
          {children}
        </div>
      </div>
    </div>
  );
};
