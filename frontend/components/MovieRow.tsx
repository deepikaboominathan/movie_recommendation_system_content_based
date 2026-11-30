"use client";

import { useRef } from "react";
import { Movie } from "@/lib/api";
import MovieCard from "./MovieCard";

type Item = Movie & { similarity?: number };

export default function MovieRow({
  title,
  movies,
  onSelect,
}: {
  title: string;
  movies: Item[];
  onSelect: (name: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);

  const scroll = (dir: number) =>
    ref.current?.scrollBy({
      left: dir * ref.current.clientWidth * 0.8,
      behavior: "smooth",
    });

  const arrow =
    "glass-strong absolute top-1/2 z-30 hidden h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full text-xl opacity-0 transition hover:scale-110 group-hover/row:opacity-100 focus-visible:opacity-100 sm:flex";

  return (
    <section className="group/row relative mb-6">
      <div className="gutter mb-1 flex items-center gap-3">
        <span className="bg-accent-gradient h-6 w-1 rounded-full" />
        <h2 className="font-display text-xl font-bold tracking-tight sm:text-2xl">
          {title}
        </h2>
      </div>

      <button
        onClick={() => scroll(-1)}
        aria-label={`Scroll ${title} left`}
        className={`${arrow} left-3`}
      >
        ‹
      </button>

      <div ref={ref} className="row-scroller no-scrollbar gutter py-6">
        {movies.map((m) => (
          <MovieCard
            key={m.MovieName}
            movie={m}
            match={
              m.similarity !== undefined
                ? Math.round(m.similarity * 100)
                : undefined
            }
            onSelect={onSelect}
          />
        ))}
      </div>

      <button
        onClick={() => scroll(1)}
        aria-label={`Scroll ${title} right`}
        className={`${arrow} right-3`}
      >
        ›
      </button>
    </section>
  );
}