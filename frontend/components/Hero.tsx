"use client";

import { useCallback, useEffect, useState } from "react";
import type { Movie } from "@/lib/api";
import { posterStyle, slideImageUrl } from "@/lib/theme";

const SLIDE_MS = 7000;

export default function Hero({
  movies,
  picked,
  onMoreLikeThis,
  onClear,
}: {
  movies: Movie[];
  picked: boolean;
  onMoreLikeThis: (name: string) => void;
  onClear: () => void;
}) {
  const n = movies.length;
  const [index, setIndex] = useState(0);
  const [seen, setSeen] = useState<number[]>([0]);
  const [status, setStatus] = useState<Record<string, "ok" | "fail">>({});
  const [paused, setPaused] = useState(false);

  // New list of movies (e.g. user picked one): start from the first slide.
  useEffect(() => {
    setIndex(0);
    setSeen([0]);
  }, [movies]);

  const current = Math.min(index, Math.max(n - 1, 0));

  // Only request the visible image and the next one, so we don't hammer the free service.
  useEffect(() => {
    if (n === 0) return;
    setSeen((s) => Array.from(new Set([...s, current, (current + 1) % n])));
  }, [current, n]);

  const go = useCallback(
    (i: number) => {
      if (n === 0) return;
      setIndex(((i % n) + n) % n);
    },
    [n]
  );

  if (n === 0) return null;
  const movie = movies[current];
  const activeUrl = slideImageUrl(movie);
  const activeStatus = status[activeUrl];
  const multi = n > 1;

  return (
    <section
      className="relative flex min-h-[88vh] items-end overflow-hidden"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      aria-roledescription="carousel"
      aria-label="Featured movies"
    >
      {/* Slides */}
      {movies.map((m, i) => {
        const url = slideImageUrl(m);
        const isActive = i === current;
        const state = status[url];
        return (
          <div
            key={m.MovieName}
            aria-hidden={!isActive}
            style={posterStyle(m.Genre)}
            className={`absolute inset-0 transition-opacity duration-1000 ${
              isActive ? "opacity-100" : "opacity-0"
            }`}
          >
            {seen.includes(i) && state !== "fail" && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={url}
                alt=""
                onLoad={() => setStatus((s) => ({ ...s, [url]: "ok" }))}
                onError={() => setStatus((s) => ({ ...s, [url]: "fail" }))}
                className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-1000 ${
                  state === "ok" ? "opacity-100" : "opacity-0"
                } ${isActive ? "kenburns" : ""}`}
              />
            )}
          </div>
        );
      })}

      {/* Scrims */}
      <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(8,8,16,0.92)_0%,rgba(8,8,16,0.55)_45%,rgba(8,8,16,0.1)_100%)]" />
      <div className="absolute inset-x-0 bottom-0 h-64 bg-gradient-to-t from-[var(--color-bg)] via-[var(--color-bg)]/70 to-transparent" />

      {/* Content */}
      <div className="relative z-10 flex w-full flex-col gap-10 px-5 pb-28 pt-36 sm:px-12 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-2xl">
          <p className="mb-4 inline-flex items-center gap-2 rounded-full glass px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.22em]">
            <span className="bg-accent-gradient h-1.5 w-1.5 rounded-full" />
            {picked ? "You picked" : "Spotlight"}
            {multi && (
              <span className="text-[var(--color-muted)]">
                {String(current + 1).padStart(2, "0")} /{" "}
                {String(n).padStart(2, "0")}
              </span>
            )}
          </p>

          <h1
            key={movie.MovieName}
            className="font-display text-5xl font-extrabold leading-[0.95] tracking-tight drop-shadow-xl sm:text-7xl"
          >
            {movie.MovieName}
          </h1>

          <div className="mt-5 flex flex-wrap items-center gap-2 text-sm">
            <span className="rounded-full bg-[var(--color-saffron)] px-3 py-1 font-bold text-black">
              ★ {movie.Rating}
            </span>
            <span className="glass rounded-full px-3 py-1">{movie.Year}</span>
            <span className="glass rounded-full px-3 py-1">
              {movie.content_rating}
            </span>
            {movie.Genre.split("/").map((g) => (
              <span key={g} className="glass rounded-full px-3 py-1">
                {g.trim()}
              </span>
            ))}
          </div>

          <p className="mt-5 max-w-xl text-base leading-relaxed text-[var(--color-text)]/85 sm:text-lg">
            Directed by <b>{movie.Director}</b>, starring <b>{movie.Actor}</b>.
            Rated {movie.Rating}/10 by {movie.PeopleVote.toLocaleString()}{" "}
            viewers.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            {picked ? (
              <button
                onClick={onClear}
                className="glass rounded-full px-7 py-3 font-bold transition hover:bg-white/20"
              >
                ← Back to browse
              </button>
            ) : (
              <button
                onClick={() => onMoreLikeThis(movie.MovieName)}
                className="bg-accent-gradient rounded-full px-7 py-3 font-bold text-black shadow-lg shadow-[var(--color-coral)]/30 transition hover:scale-[1.03] hover:brightness-110"
              >
                ✦ More like this
              </button>
            )}

            {activeStatus === "ok" ? (
              <span className="text-xs text-[var(--color-muted)]">
                AI-generated artwork
              </span>
            ) : activeStatus === "fail" ? null : (
              <span className="flex items-center gap-2 text-xs text-[var(--color-muted)]">
                <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--color-saffron)]" />
                Painting artwork…
              </span>
            )}
          </div>
        </div>

        {/* Slide selector with timer */}
        {multi && (
          <nav
            aria-label="Choose slide"
            className="flex w-full gap-2 lg:w-auto lg:max-w-xl"
          >
            {movies.map((m, i) => {
              const isActive = i === current;
              return (
                <button
                  key={m.MovieName}
                  onClick={() => go(i)}
                  aria-label={`Show ${m.MovieName}`}
                  aria-current={isActive}
                  className="group flex-1 text-left lg:w-32 lg:flex-none"
                >
                  <span
                    className={`mb-2 hidden truncate text-xs font-medium transition lg:block ${
                      isActive
                        ? "text-white"
                        : "text-[var(--color-subtle)] group-hover:text-white"
                    }`}
                  >
                    {m.MovieName}
                  </span>
                  <span className="block h-[3px] overflow-hidden rounded-full bg-white/20">
                    {isActive && (
                      <span
                        key={current}
                        onAnimationEnd={() => go(current + 1)}
                        className="progress-fill bg-accent-gradient block h-full w-full"
                        style={{
                          animationDuration: `${SLIDE_MS}ms`,
                          animationPlayState: paused ? "paused" : "running",
                        }}
                      />
                    )}
                  </span>
                </button>
              );
            })}
          </nav>
        )}
      </div>
    </section>
  );
}