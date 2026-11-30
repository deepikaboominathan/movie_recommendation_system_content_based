import { cn } from "@/lib/cn";

/** Loading placeholder. Size it with className, e.g. "h-6 w-40". */
export default function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn("skeleton", className)} />;
}

/** Poster-shaped skeleton matching MovieCard dimensions. */
export function PosterSkeleton() {
  return (
    <div className="w-(--card-w)">
      <Skeleton className="aspect-2/3 w-full" />
      <Skeleton className="mt-2 h-4 w-3/4" />
      <Skeleton className="mt-1.5 h-3 w-1/2" />
    </div>
  );
}