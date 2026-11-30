"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import SearchBox from "./SearchBox";

export default function Navbar({
  onSelect,
  onHome,
}: {
  onSelect: (name: string) => void;
  onHome: () => void;
}) {
  const [solid, setSolid] = useState(false);

  useEffect(() => {
    const onScroll = () => setSolid(window.scrollY > 40);
    onScroll();

    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header className="fixed inset-x-0 top-3 z-50 px-3 sm:top-4 sm:px-6">
      <div
        className={`mx-auto flex max-w-6xl items-center justify-between gap-3 rounded-full border px-4 py-2.5 backdrop-blur-xl transition-all duration-300 sm:px-6 ${
          solid
            ? "border-white/10 bg-[#0b0b14]/95 shadow-2xl shadow-black/50"
            : "border-white/10 bg-[#0b0b14]/50"
        }`}
      >
        {/* TamilFlix Logo */}
        <button
          onClick={onHome}
          aria-label="TamilFlix home"
          className="flex shrink-0 items-center overflow-hidden transition-transform duration-300 hover:scale-[1.03]"
        >
          <Image
            src="/tamilflix-logo.png"
            alt="TamilFlix"
            width={600}
            height={300}
            priority
            unoptimized
            className="h-12 w-[150px] object-cover object-left sm:h-14 sm:w-[180px]"
          />
        </button>

        {/* Movie Search */}
        <div className="ml-auto min-w-0 flex-1 max-w-md">
          <SearchBox onSelect={onSelect} />
        </div>
      </div>
    </header>
  );
}