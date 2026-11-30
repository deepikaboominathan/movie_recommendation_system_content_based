import { cn } from "@/lib/cn";

/** Audience rating out of 10. Renders nothing when the rating is unknown. */
export default function RatingBadge({
  rating,
  className,
}: {
  rating: number | null | undefined;
  className?: string;
}) {
  if (rating === null || rating === undefined) return null;

  return (
    <span
      className={cn("inline-flex items-center gap-1 text-sm font-medium text-gold", className)}
      aria-label={`Rated ${rating.toFixed(1)} out of 10`}
    >
      <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="currentColor" aria-hidden="true">
        <path d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3 6.1 20.6l1.3-6.6L2.5 9.4l6.6-.8z" />
      </svg>
      {rating.toFixed(1)}
    </span>
  );
}