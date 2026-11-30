"use client";

import { Movie } from "@/lib/api";
import { posterStyle } from "@/lib/theme";

export default function MovieCard({
  movie,
  match,
  onSelect,
  fluid = false,
}: {
  movie: Movie;
  match?: number;
  onSelect: (name: string) => void;
  /** true = fill its grid cell instead of using the fixed row width */
  fluid?: boolean;
}) {
  return (
    <button
      onClick={() => onSelect(movie.MovieName)}
      style={posterStyle(movie.Genre)}
      aria-label={`${movie.MovieName}, ${movie.Year}, rated ${movie.Rating}`}
      className={`group relative aspect-[2/3] overflow-hidden rounded-2xl border border-white/10 text-left shadow-lg shadow-black/40 transition duration-300 hover:-translate-y-1 hover:border-[var(--color-saffron)]/60 hover:shadow-2xl hover:shadow-[var(--color-coral)]/20 ${
        fluid ? "w-full" : "w-[var(--card-w)]"
      }`}
    >
      {/* Big faded initial acts as quiet poster art */}
      <span
        aria-hidden
        className="font-display pointer-events-none absolute -right-2 -top-6 select-none text-[9rem] font-extrabold leading-none text-white/[0.07]"
      >
        {movie.MovieName.charAt(0)}
      </span>
      <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/10 to-transparent" />

      {/* Top badges */}
      <div className="absolute inset-x-2.5 top-2.5 flex items-start justify-between gap-2">
        <span className="rounded-full bg-black/60 px-2 py-0.5 text-[11px] font-bold text-[var(--color-saffron)] backdrop-blur">
          ★ {movie.Rating}
        </span>
        {match !== undefined && (
          <span className="rounded-full bg-[var(--color-mint)] px-2 py-0.5 text-[11px] font-bold text-black">
            {match}% match
          </span>
        )}
      </div>

      {/* Title */}
      <div className="absolute inset-x-0 bottom-0 p-3">
        <h3 className="font-display text-base font-bold leading-tight sm:text-lg">
          {movie.MovieName}
        </h3>
        <p className="mt-1 text-[11px] text-[var(--color-muted)]">
          {movie.Year} · {movie.Genre.split("/")[0]}
        </p>
      </div>

      {/* Hover / keyboard-focus details: solid, so nothing shows through */}
      <div className="absolute inset-x-0 bottom-0 translate-y-full space-y-1.5 rounded-t-2xl border-t border-white/10 bg-[#0b0b14] p-3 transition-transform duration-300 group-hover:translate-y-0 group-focus-visible:translate-y-0">
        <h3 className="font-display text-base font-bold leading-tight">
          {movie.MovieName}
        </h3>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="font-bold text-[var(--color-saffron)]">
            ★ {movie.Rating}
          </span>
          <span className="rounded-full border border-white/20 px-1.5">
            {movie.content_rating}
          </span>
          <span className="text-[var(--color-muted)]">{movie.Year}</span>
        </div>
        <p className="text-[11px] text-[var(--color-text)]/80">
          {movie.Genre.split("/").join(" • ")}
        </p>
        <p className="text-[11px] text-[var(--color-muted)]">
          <span className="text-[var(--color-subtle)]">Dir</span>{" "}
          {movie.Director}
        </p>
        <p className="text-[11px] text-[var(--color-muted)]">
          <span className="text-[var(--color-subtle)]">Cast</span> {movie.Actor}
        </p>
      </div>
    </button>
  );
}