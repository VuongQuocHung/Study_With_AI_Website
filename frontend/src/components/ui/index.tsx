import React from 'react';

// ============================================================
// Badge
// ============================================================
type BadgeVariant = 'success' | 'warning' | 'danger' | 'info';

interface BadgeProps {
  variant: BadgeVariant;
  children: React.ReactNode;
  className?: string;
}

const badgeStyles: Record<BadgeVariant, string> = {
  success: 'bg-success/10 text-success border border-success/20',
  warning: 'bg-warning/10 text-warning border border-warning/20',
  danger: 'bg-danger/10 text-danger border border-danger/20',
  info: 'bg-info/10 text-info border border-info/20',
};

export const Badge: React.FC<BadgeProps> = ({ variant, children, className = '' }) => (
  <span
    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${badgeStyles[variant]} ${className}`}
  >
    {children}
  </span>
);

// ============================================================
// ProgressBar
// ============================================================
interface ProgressBarProps {
  value: number;
  color?: string;
  size?: 'sm' | 'md';
  className?: string;
  showLabel?: boolean;
}

export const ProgressBar: React.FC<ProgressBarProps> = ({
  value,
  color = 'bg-primary',
  size = 'md',
  className = '',
  showLabel = false,
}) => {
  const clampedValue = Math.min(100, Math.max(0, value));
  const heightClass = size === 'sm' ? 'h-1.5' : 'h-2.5';

  return (
    <div className={`w-full ${className}`}>
      {showLabel && (
        <div className="mb-1 flex justify-between text-xs text-text-secondary">
          <span>Tiến trình</span>
          <span className="font-medium text-text-primary">{clampedValue}%</span>
        </div>
      )}
      <div className={`w-full ${heightClass} overflow-hidden rounded-full bg-gray-100`}>
        <div
          className={`${heightClass} rounded-full ${color} transition-all duration-500 ease-out`}
          style={{ width: `${clampedValue}%` }}
        />
      </div>
    </div>
  );
};

// ============================================================
// Card
// ============================================================
interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: 'sm' | 'md' | 'lg';
  hover?: boolean;
}

const cardPaddingMap = {
  sm: 'p-3',
  md: 'p-5',
  lg: 'p-7',
};

export const Card: React.FC<CardProps> = ({
  children,
  className = '',
  padding = 'md',
  hover = false,
}) => (
  <div
    className={`rounded-2xl border border-border bg-surface shadow-soft ${cardPaddingMap[padding]} transition-all duration-300 ${
      hover ? 'cursor-pointer hover-lift' : ''
    } ${className}`}
  >
    {children}
  </div>
);

// ============================================================
// Button
// ============================================================
type ButtonVariant = 'primary' | 'outline' | 'ghost';
type ButtonSize = 'sm' | 'md' | 'lg';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: React.ReactNode;
  icon?: React.ReactNode;
  fullWidth?: boolean;
}

const buttonVariantMap: Record<ButtonVariant, string> = {
  primary:
    'bg-gradient-to-r from-primary to-primary-dark text-white hover:shadow-glow-primary hover:-translate-y-0.5 shadow-soft border border-transparent',
  outline:
    'border-2 border-primary/20 text-primary hover:border-primary hover:bg-primary/5 hover:-translate-y-0.5 shadow-sm',
  ghost:
    'text-text-secondary hover:bg-black/5 hover:text-text-primary',
};

const buttonSizeMap: Record<ButtonSize, string> = {
  sm: 'px-3 py-1.5 text-sm gap-1.5',
  md: 'px-4 py-2 text-sm gap-2',
  lg: 'px-6 py-3 text-base gap-2',
};

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  children,
  icon,
  fullWidth = false,
  className = '',
  ...props
}) => (
  <button
    className={`inline-flex items-center justify-center rounded-xl font-medium transition-all duration-200 focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 active-press ${buttonVariantMap[variant]} ${buttonSizeMap[size]} ${fullWidth ? 'w-full' : ''} ${className}`}
    {...props}
  >
    {icon && <span className="flex-shrink-0">{icon}</span>}
    {children}
  </button>
);

// ============================================================
// Tag
// ============================================================
interface TagProps {
  label: string;
  color?: string;
  className?: string;
}

export const Tag: React.FC<TagProps> = ({ label, color = 'primary', className = '' }) => {
  const colorMap: Record<string, string> = {
    primary: 'bg-primary/10 text-primary border-primary/20',
    secondary: 'bg-secondary/10 text-secondary border-secondary/20',
    success: 'bg-success/10 text-success border-success/20',
    warning: 'bg-warning/10 text-warning border-warning/20',
    danger: 'bg-danger/10 text-danger border-danger/20',
    info: 'bg-info/10 text-info border-info/20',
  };

  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${colorMap[color] || colorMap.primary} ${className}`}
    >
      {label}
    </span>
  );
};

// ============================================================
// Skeleton — shimmer loading placeholder
// ============================================================
interface SkeletonProps {
  className?: string;
  width?: string;
  height?: string;
  rounded?: 'sm' | 'md' | 'lg' | 'full';
}

const skeletonRoundedMap = {
  sm: 'rounded',
  md: 'rounded-lg',
  lg: 'rounded-xl',
  full: 'rounded-full',
};

export const Skeleton: React.FC<SkeletonProps> = ({
  className = '',
  width,
  height = '16px',
  rounded = 'md',
}) => (
  <div
    className={`skeleton animate-pulse ${skeletonRoundedMap[rounded]} ${className}`}
    style={{ width: width || '100%', height }}
    aria-hidden="true"
  />
);

// ── Preset skeletons ──
export const SkeletonCard: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`rounded-xl border border-border bg-surface p-5 ${className}`}>
    <Skeleton height="14px" width="40%" className="mb-3" />
    <Skeleton height="10px" width="80%" className="mb-2" />
    <Skeleton height="10px" width="60%" className="mb-4" />
    <Skeleton height="8px" width="100%" rounded="full" />
  </div>
);

export const SkeletonList: React.FC<{ rows?: number; className?: string }> = ({ rows = 4, className = '' }) => (
  <div className={`space-y-3 ${className}`}>
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="flex items-center gap-3 rounded-xl border border-border bg-surface p-3.5">
        <Skeleton width="20px" height="20px" rounded="full" />
        <div className="flex-1 space-y-2">
          <Skeleton height="12px" width={`${60 + Math.random() * 30}%`} />
          <Skeleton height="8px" width="40%" />
        </div>
      </div>
    ))}
  </div>
);

// ============================================================
// Spinner
// ============================================================
interface SpinnerProps {
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

export const Spinner: React.FC<SpinnerProps> = ({ size = 'md', className = '' }) => {
  const sizeClass = size === 'sm' ? 'spinner spinner-sm' : size === 'lg' ? 'spinner w-10 h-10' : 'spinner';
  return <div className={`${sizeClass} ${className}`} role="status" aria-label="Đang tải" />;
};

// ============================================================
// Empty State
// ============================================================
interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: { label: string; onClick: () => void };
}

export const EmptyState: React.FC<EmptyStateProps> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
    {icon ? (
      <div className="mb-4">{icon}</div>
    ) : (
      <svg className="mb-4 h-24 w-24 text-border" viewBox="0 0 96 96" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="16" y="24" width="64" height="48" rx="8" stroke="currentColor" strokeWidth="2" strokeDasharray="4 3" />
        <circle cx="48" cy="48" r="12" stroke="currentColor" strokeWidth="2" />
        <path d="M44 48L47 51L53 45" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M32 80L48 68L64 80" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      </svg>
    )}
    <h3 className="text-lg font-bold text-text-primary mb-1">{title}</h3>
    {description && <p className="text-sm text-text-secondary max-w-sm mb-4">{description}</p>}
    {action && (
      <Button variant="primary" size="md" onClick={action.onClick}>
        {action.label}
      </Button>
    )}
  </div>
);

export * from './CollapsibleFolder';

