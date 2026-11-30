"use client";

import { useEffect, useRef, useState } from "react";
import { Movie, searchMovies } from "@/lib/api";

export default function SearchBox({
  onSelect,
}: {
  onSelect: (name: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Movie[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!query.trim()) {
      setResults([]);
      return;
    }
    const t = setTimeout(async () => {
      try {
        setResults(await searchMovies(query));
        setActive(0);
      } catch {
        setResults([]);
      }
    }, 250);
    return () => clearTimeout(t);
  }, [query]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const pick = (name: string) => {
    setQuery("");
    setResults([]);
    setOpen(false);
    onSelect(name);
  };

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => Math.min(a + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && results[active]) {
      pick(results[active].MovieName);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div ref={box} className="relative w-full max-w-[13rem] sm:max-w-xs">
      <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-2 transition focus-within:border-[var(--color-saffron)]/70 focus-within:bg-white/10">
        <svg
          viewBox="0 0 24 24"
          className="h-4 w-4 shrink-0 text-[var(--color-muted)]"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
        >
          <circle cx="11" cy="11" r="7" />
          <path d="m20 20-3.5-3.5" />
        </svg>
        <input
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
          placeholder="Search Tamil movies"
          aria-label="Search Tamil movies"
          className="w-full bg-transparent text-sm text-white outline-none placeholder:text-[var(--color-subtle)]"
        />
      </div>

      {open && results.length > 0 && (
        <ul className="glass-strong absolute right-0 mt-3 w-full min-w-[15rem] overflow-hidden rounded-2xl p-1.5 shadow-2xl shadow-black/50">
          {results.map((m, i) => (
            <li
              key={m.MovieName}
              onMouseEnter={() => setActive(i)}
              onClick={() => pick(m.MovieName)}
              className={`flex cursor-pointer items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                i === active ? "bg-white/10" : ""
              }`}
            >
              <span className="truncate font-medium">{m.MovieName}</span>
              <span className="shrink-0 text-xs text-[var(--color-muted)]">
                {m.Year}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}