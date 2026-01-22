"use client";

import { Menu, Search, Upload, User } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

interface HeaderProps {
  onMenuClick?: () => void;
}

export function Header({ onMenuClick }: HeaderProps) {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState("");

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      router.push(`/search?q=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  return (
    <header className="fixed top-0 left-0 right-0 z-50 flex items-center justify-between h-14 px-4 bg-[var(--background)] border-b border-[var(--border-color)]">
      {/* Left section */}
      <div className="flex items-center gap-4">
        <button
          onClick={onMenuClick}
          className="p-2 rounded-full hover:bg-[var(--card-background)] transition-colors"
          aria-label="Toggle menu"
        >
          <Menu className="w-6 h-6" />
        </button>

        <Link href="/" className="flex items-center gap-1">
          <div className="w-8 h-8 bg-[var(--accent)] rounded-lg flex items-center justify-center">
            <span className="text-white font-bold text-sm">PV</span>
          </div>
          <span className="text-xl font-semibold hidden sm:block">PVSP</span>
        </Link>
      </div>

      {/* Center section - Search */}
      <form onSubmit={handleSearch} className="flex-1 max-w-2xl mx-4">
        <div className="flex">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search"
            className="flex-1 px-4 py-2 bg-[var(--background)] border border-[var(--border-color)] rounded-l-full focus:outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            className="px-6 py-2 bg-[var(--card-background)] border border-l-0 border-[var(--border-color)] rounded-r-full hover:bg-[var(--card-hover)] transition-colors"
            aria-label="Search"
          >
            <Search className="w-5 h-5" />
          </button>
        </div>
      </form>

      {/* Right section */}
      <div className="flex items-center gap-2">
        <Link
          href="/admin"
          className="p-2 rounded-full hover:bg-[var(--card-background)] transition-colors"
          aria-label="Upload"
        >
          <Upload className="w-6 h-6" />
        </Link>
        <Link
          href="/admin"
          className="p-2 rounded-full hover:bg-[var(--card-background)] transition-colors"
          aria-label="Account"
        >
          <User className="w-6 h-6" />
        </Link>
      </div>
    </header>
  );
}
