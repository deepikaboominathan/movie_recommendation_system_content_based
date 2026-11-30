import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

type ChipProps = {
  children: ReactNode;
  /** Highlights the chip (used for selected genres and moods). */
  active?: boolean;
  onClick?: () => void;
  /** When set, the chip shows a remove button (used for active filters). */
  onRemove?: () => void;
  removeLabel?: string;
  className?: string;
};

const look = (active: boolean) =>
  active
    ? "border-crimson/70 bg-crimson-wash text-text"
    : "border-line-strong bg-white/5 text-muted hover:text-text hover:border-white/30";

export default function Chip({
  children,
  active = false,
  onClick,
  onRemove,
  removeLabel = "Remove filter",
  className,
}: ChipProps) {
  const shared =
    "inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-sm transition-colors";

  if (onRemove) {
    return (
      <span className={cn(shared, look(true), className)}>
        {children}
        <button
          type="button"
          onClick={onRemove}
          aria-label={removeLabel}
          className="-mr-1 grid h-5 w-5 place-items-center rounded-full text-muted hover:bg-white/10 hover:text-text"
        >
          <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M6 6l12 12M18 6 6 18" />
          </svg>
        </button>
      </span>
    );
  }

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        aria-pressed={active}
        className={cn(shared, look(active), className)}
      >
        {children}
      </button>
    );
  }

  return <span className={cn(shared, look(active), className)}>{children}</span>;
}