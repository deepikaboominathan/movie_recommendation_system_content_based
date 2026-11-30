"use client";

export type SortKey = "rating" | "votes" | "newest" | "az";

export const ERAS = [
  { value: "any", label: "Any era" },
  { value: "2020s", label: "2020s" },
  { value: "2010s", label: "2010s" },
  { value: "2000s", label: "2000s" },
  { value: "1990s", label: "1990s" },
  { value: "classic", label: "Before 1990" },
];

export const RATINGS = [
  { value: 0, label: "Any rating" },
  { value: 6, label: "6+ ★" },
  { value: 7, label: "7+ ★" },
  { value: 8, label: "8+ ★" },
];

export const SORTS: { value: SortKey; label: string }[] = [
  { value: "rating", label: "Top rated" },
  { value: "votes", label: "Most watched" },
  { value: "newest", label: "Newest" },
  { value: "az", label: "A to Z" },
];

const select =
  "rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm text-[var(--color-text)] outline-none transition hover:bg-white/10 focus:border-[var(--color-saffron)]/70";

export default function FilterBar({
  genres,
  genre,
  onGenre,
  minRating,
  onMinRating,
  era,
  onEra,
  sort,
  onSort,
  count,
  active,
  onClear,
}: {
  genres: string[];
  genre: string;
  onGenre: (g: string) => void;
  minRating: number;
  onMinRating: (n: number) => void;
  era: string;
  onEra: (e: string) => void;
  sort: SortKey;
  onSort: (s: SortKey) => void;
  count: number;
  active: boolean;
  onClear: () => void;
}) {
  return (
    <div className="gutter mb-6 space-y-4">
      {/* Genre chips */}
      <div
        className="no-scrollbar flex gap-2 overflow-x-auto pb-1"
        role="group"
        aria-label="Filter by genre"
      >
        {["All", ...genres].map((g) => {
          const on = g === genre;
          return (
            <button
              key={g}
              onClick={() => onGenre(g)}
              aria-pressed={on}
              className={`shrink-0 rounded-full border px-4 py-1.5 text-sm font-medium transition ${
                on
                  ? "bg-accent-gradient border-transparent text-black"
                  : "border-white/10 bg-white/5 text-[var(--color-muted)] hover:bg-white/10 hover:text-white"
              }`}
            >
              {g}
            </button>
          );
        })}
      </div>

      {/* Dropdowns + count */}
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label="Minimum rating"
          value={minRating}
          onChange={(e) => onMinRating(Number(e.target.value))}
          className={select}
        >
          {RATINGS.map((r) => (
            <option key={r.value} value={r.value} className="bg-[#11111c]">
              {r.label}
            </option>
          ))}
        </select>

        <select
          aria-label="Era"
          value={era}
          onChange={(e) => onEra(e.target.value)}
          className={select}
        >
          {ERAS.map((e) => (
            <option key={e.value} value={e.value} className="bg-[#11111c]">
              {e.label}
            </option>
          ))}
        </select>

        <select
          aria-label="Sort by"
          value={sort}
          onChange={(e) => onSort(e.target.value as SortKey)}
          className={select}
        >
          {SORTS.map((s) => (
            <option key={s.value} value={s.value} className="bg-[#11111c]">
              Sort: {s.label}
            </option>
          ))}
        </select>

        {active && (
          <>
            <span className="ml-1 text-sm text-[var(--color-muted)]">
              {count} {count === 1 ? "movie" : "movies"}
            </span>
            <button
              onClick={onClear}
              className="rounded-full px-3 py-2 text-sm font-medium text-[var(--color-saffron)] transition hover:bg-white/10"
            >
              Clear filters
            </button>
          </>
        )}
      </div>
    </div>
  );
}