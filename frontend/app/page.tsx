"use client";

import { useEffect, useMemo, useState } from "react";
import FilterBar from "@/components/FilterBar";
import type { SortKey } from "@/components/FilterBar";
import Hero from "@/components/Hero";
import MovieCard from "@/components/MovieCard";
import MovieRow from "@/components/MovieRow";
import Navbar from "@/components/Navbar";
import { getAllMovies, getRecommendations } from "@/lib/api";
import type { Movie, RecommendResponse } from "@/lib/api";

const has = (m: Movie, g: string) => m.Genre.toLowerCase().includes(g);

function inEra(year: number, era: string) {
  switch (era) {
    case "2020s":
      return year >= 2020;
    case "2010s":
      return year >= 2010 && year < 2020;
    case "2000s":
      return year >= 2000 && year < 2010;
    case "1990s":
      return year >= 1990 && year < 2000;
    case "classic":
      return year < 1990;
    default:
      return true;
  }
}

export default function Home() {
  const [all, setAll] = useState<Movie[]>([]);
  const [data, setData] = useState<RecommendResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Filters
  const [genre, setGenre] = useState("All");
  const [minRating, setMinRating] = useState(0);
  const [era, setEra] = useState("any");
  const [sort, setSort] = useState<SortKey>("rating");

  useEffect(() => {
    getAllMovies()
      .then(setAll)
      .catch(() =>
        setError("Could not reach the backend. Is it running on port 8000?")
      )
      .finally(() => setLoading(false));
  }, []);

  async function handleSelect(name: string) {
    setError("");
    try {
      setData(await getRecommendations(name, 15));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch {
      setError("Could not load recommendations.");
    }
  }

  // Top 5 movies become the hero slides.
  const spotlight = useMemo(
    () =>
      [...all]
        .sort((a, b) => b.Rating - a.Rating || b.PeopleVote - a.PeopleVote)
        .slice(0, 5),
    [all]
  );

  const heroMovies = useMemo(
    () => (data ? [data.selected] : spotlight),
    [data, spotlight]
  );

  // Genre chips: the 10 most common genres in the data.
  const genres = useMemo(() => {
    const counts = new Map<string, number>();
    for (const m of all) {
      for (const g of m.Genre.split("/")) {
        const name = g.trim();
        if (name) counts.set(name, (counts.get(name) ?? 0) + 1);
      }
    }
    return [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 10)
      .map(([name]) => name);
  }, [all]);

  const filtersActive =
    genre !== "All" || minRating > 0 || era !== "any" || sort !== "rating";

  const filtered = useMemo(() => {
    const list = all.filter(
      (m) =>
        (genre === "All" || has(m, genre.toLowerCase())) &&
        m.Rating >= minRating &&
        inEra(m.Year, era)
    );
    const sorters: Record<SortKey, (a: Movie, b: Movie) => number> = {
      rating: (a, b) => b.Rating - a.Rating || b.PeopleVote - a.PeopleVote,
      votes: (a, b) => b.PeopleVote - a.PeopleVote,
      newest: (a, b) => b.Year - a.Year || b.Rating - a.Rating,
      az: (a, b) => a.MovieName.localeCompare(b.MovieName),
    };
    return list.sort(sorters[sort]);
  }, [all, genre, minRating, era, sort]);

  function clearFilters() {
    setGenre("All");
    setMinRating(0);
    setEra("any");
    setSort("rating");
  }

  // Default browse rows: fewer rows, max 12 movies each, and genre rows never repeat a movie.
  const rows = useMemo(() => {
    const byRating = [...all].sort((a, b) => b.Rating - a.Rating);
    const byVotes = [...all].sort((a, b) => b.PeopleVote - a.PeopleVote);

    const defs: { title: string; list: Movie[]; dedupe: boolean }[] = [
      { title: "Top Rated", list: byRating, dedupe: false },
      { title: "Most Watched", list: byVotes, dedupe: false },
      {
        title: "Action Blockbusters",
        list: byVotes.filter((m) => has(m, "action")),
        dedupe: true,
      },
      {
        title: "Acclaimed Dramas",
        list: byRating.filter((m) => has(m, "drama")),
        dedupe: true,
      },
      {
        title: "Romance",
        list: byRating.filter((m) => has(m, "romance")),
        dedupe: true,
      },
      {
        title: "Thrillers & Crime",
        list: byRating.filter((m) => has(m, "thriller") || has(m, "crime")),
        dedupe: true,
      },
      {
        title: "Comedy",
        list: byRating.filter((m) => has(m, "comedy")),
        dedupe: true,
      },
      {
        title: "Timeless Classics",
        list: byRating.filter((m) => m.Year < 2000),
        dedupe: true,
      },
      {
        title: "New Releases",
        list: all
          .filter((m) => m.Year >= 2022)
          .sort((a, b) => b.Year - a.Year || b.Rating - a.Rating),
        dedupe: true,
      },
    ];

    const shown = new Set<string>();
    const out: { title: string; movies: Movie[] }[] = [];
    for (const d of defs) {
      const fresh = (
        d.dedupe ? d.list.filter((m) => !shown.has(m.MovieName)) : d.list
      ).slice(0, 12);
      if (fresh.length < 4) continue;
      if (d.dedupe) fresh.forEach((m) => shown.add(m.MovieName));
      out.push({ title: d.title, movies: fresh });
    }
    return out;
  }, [all]);

  const sameDirector = data
    ? all.filter(
        (m) =>
          m.Director === data.selected.Director &&
          m.MovieName !== data.selected.MovieName
      )
    : [];
  const sameActor = data
    ? all.filter(
        (m) =>
          m.Actor === data.selected.Actor &&
          m.MovieName !== data.selected.MovieName
      )
    : [];

  return (
    <main className="min-h-screen bg-[var(--color-bg)] text-[var(--color-text)]">
      <Navbar onSelect={handleSelect} onHome={() => setData(null)} />

      {loading && (
        <div className="gutter pt-36">
          <div className="skeleton h-12 w-72 rounded-2xl" />
          <div className="mt-8 flex gap-4">
            {Array.from({ length: 7 }).map((_, i) => (
              <div
                key={i}
                className="skeleton aspect-[2/3] w-[var(--card-w)] shrink-0 rounded-2xl"
              />
            ))}
          </div>
        </div>
      )}

      {error && (
        <p className="gutter pt-32 font-medium text-[var(--color-coral)]">
          {error}
        </p>
      )}

      {heroMovies.length > 0 && (
        <Hero
          movies={heroMovies}
          picked={!!data}
          onMoreLikeThis={handleSelect}
          onClear={() => setData(null)}
        />
      )}

      {all.length > 0 && (
        <div className="relative z-10 -mt-16">
          {data && (
            <>
              <MovieRow
                title={`Because you picked ${data.selected.MovieName}`}
                movies={data.recommendations}
                onSelect={handleSelect}
              />
              {sameDirector.length > 0 && (
                <MovieRow
                  title={`More from ${data.selected.Director}`}
                  movies={sameDirector}
                  onSelect={handleSelect}
                />
              )}
              {sameActor.length > 0 && (
                <MovieRow
                  title={`More with ${data.selected.Actor}`}
                  movies={sameActor}
                  onSelect={handleSelect}
                />
              )}
            </>
          )}

          <FilterBar
            genres={genres}
            genre={genre}
            onGenre={setGenre}
            minRating={minRating}
            onMinRating={setMinRating}
            era={era}
            onEra={setEra}
            sort={sort}
            onSort={setSort}
            count={filtered.length}
            active={filtersActive}
            onClear={clearFilters}
          />

          {filtersActive ? (
            filtered.length > 0 ? (
              <div className="gutter grid grid-cols-2 gap-4 pb-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6">
                {filtered.map((m) => (
                  <MovieCard
                    key={m.MovieName}
                    movie={m}
                    onSelect={handleSelect}
                    fluid
                  />
                ))}
              </div>
            ) : (
              <div className="gutter py-16 text-center">
                <p className="font-display text-xl font-bold">
                  No movies match these filters
                </p>
                <button
                  onClick={clearFilters}
                  className="bg-accent-gradient mt-4 rounded-full px-6 py-2.5 font-bold text-black"
                >
                  Clear filters
                </button>
              </div>
            )
          ) : (
            rows.map((r) => (
              <MovieRow
                key={r.title}
                title={r.title}
                movies={r.movies}
                onSelect={handleSelect}
              />
            ))
          )}

          <footer className="gutter pb-12 pt-6 text-xs text-[var(--color-subtle)]">
            Content-based filtering · TF-IDF + cosine similarity on genre,
            director, actor and ratings · Slide artwork is AI-generated
          </footer>
        </div>
      )}
    </main>
  );
}