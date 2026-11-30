const GENRE_COLORS: Record<string, [string, string]> = {
  action: ["#7f1d1d", "#1a0a0a"],
  thriller: ["#1e3a5f", "#050b14"],
  crime: ["#3f3f46", "#09090b"],
  horror: ["#3b0764", "#0a0210"],
  romance: ["#9d174d", "#1a0a12"],
  comedy: ["#a16207", "#1a1205"],
  "sci-fi": ["#0f766e", "#031a18"],
  historical: ["#92400e", "#1a0f05"],
  period: ["#92400e", "#1a0f05"],
  war: ["#365314", "#0a1204"],
  sports: ["#1d4ed8", "#050a1a"],
  political: ["#6b21a8", "#0f0518"],
  biography: ["#0e7490", "#041419"],
  fantasy: ["#7e22ce", "#0d0518"],
  adventure: ["#b45309", "#1a0e04"],
  family: ["#be185d", "#1a0a12"],
  drama: ["#44403c", "#0c0a09"],
};

export function posterStyle(genre: string) {
  const g = genre.toLowerCase();
  const key = Object.keys(GENRE_COLORS).find((k) => g.includes(k)) ?? "drama";
  const [a, b] = GENRE_COLORS[key];
  return { backgroundImage: `linear-gradient(160deg, ${a} 0%, ${b} 100%)` };
}

const MOODS: Record<string, string> = {
  action: "explosive energy, motion blur, sparks and dust, intense red and orange tones",
  thriller: "tense atmosphere, long shadows, cold blue-teal palette, rain-slick streets",
  crime: "gritty noir mood, dim sodium street lights, smoke and shadow",
  horror: "eerie fog, haunted old house at night, deep purple and black tones",
  romance: "warm golden-hour glow, soft bokeh, monsoon rain, tender mood",
  comedy: "bright cheerful colours, playful village festival atmosphere",
  "sci-fi": "futuristic neon city, glowing machinery, teal and magenta light",
  historical: "ancient temple architecture, royal palace, epic scale, warm bronze tones",
  period: "vintage 1960s Madras streets, film-grain nostalgia, sepia and amber tones",
  war: "smoke-filled battlefield at dawn, desaturated earthy tones",
  sports: "stadium floodlights, dust and sweat, triumphant low-angle view",
  political: "massive crowd, flags and banners, dramatic stage lighting",
  biography: "intimate portrait mood, symbolic objects, soft window light",
  fantasy: "mythical landscape, glowing mist, epic otherworldly scale",
  adventure: "lush Western Ghats jungle, misty mountains, sense of journey",
  family: "warm courtyard home, oil lamps, festive marigold garlands",
  drama: "emotional, quiet, dramatic side lighting, rural Tamil Nadu landscape",
};

type SlideSource = { MovieName: string; Genre: string; Year: number };

function hash(str: string): number {
  let h = 0;
  for (let i = 0; i < str.length; i++) {
    h = (h * 31 + str.charCodeAt(i)) >>> 0;
  }
  return h;
}

export function slidePrompt(movie: SlideSource): string {
  const genres = movie.Genre.split("/")
    .map((genre) => genre.trim())
    .filter(Boolean);
  const genreText = genres.join(", ") || "drama";
  const lower = genreText.toLowerCase();
  const moodKey = Object.keys(MOODS).find((key) => lower.includes(key)) ?? "drama";
  const decade = Math.floor(movie.Year / 10) * 10;
  const era = Number.isFinite(decade) ? `, styled to feel like the ${decade}s` : "";

  return (
    `Cinematic widescreen key art for a Tamil ${genreText} film titled "${movie.MovieName}". ` +
    `${MOODS[moodKey]}${era}. South Indian setting, dramatic lighting, rich colour grade, ` +
    `painterly concept art, wide composition with empty space on the left. ` +
    `No text, no letters, no logos, no watermark, no recognisable real people.`
  );
}

export function slideImageUrl(movie: SlideSource, w = 1280, h = 720): string {
  const prompt = encodeURIComponent(slidePrompt(movie));
  const seed = hash(movie.MovieName) % 1_000_000;
  return `https://image.pollinations.ai/prompt/${prompt}?width=${w}&height=${h}&nologo=true&model=flux&seed=${seed}`;
}