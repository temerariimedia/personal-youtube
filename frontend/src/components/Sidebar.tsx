"use client";

import { Home, ListVideo, Clock, ThumbsUp, Settings } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

interface SidebarProps {
  isOpen: boolean;
}

const navItems = [
  { icon: Home, label: "Home", href: "/" },
  { icon: ListVideo, label: "Playlists", href: "/playlists" },
  { icon: Clock, label: "Recent", href: "/?sort=recent" },
  { icon: ThumbsUp, label: "Popular", href: "/?sort=popular" },
];

const adminItems = [
  { icon: Settings, label: "Admin", href: "/admin" },
];

export function Sidebar({ isOpen }: SidebarProps) {
  const pathname = usePathname();

  return (
    <aside
      className={cn(
        "fixed top-14 left-0 z-40 h-[calc(100vh-3.5rem)] bg-[var(--background)] transition-all duration-300 overflow-y-auto",
        isOpen ? "w-60" : "w-[72px]"
      )}
    >
      <nav className="flex flex-col py-3">
        {/* Main navigation */}
        <div className="px-3">
          {navItems.map((item) => {
            const isActive = pathname === item.href ||
              (item.href !== "/" && pathname.startsWith(item.href));

            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-6 px-3 py-2.5 rounded-lg transition-colors",
                  isActive
                    ? "bg-[var(--card-background)]"
                    : "hover:bg-[var(--card-background)]"
                )}
              >
                <item.icon className="w-6 h-6 flex-shrink-0" />
                {isOpen && (
                  <span className="text-sm font-medium truncate">
                    {item.label}
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        {/* Divider */}
        <div className="my-3 border-t border-[var(--border-color)]" />

        {/* Admin section */}
        <div className="px-3">
          {isOpen && (
            <h3 className="px-3 mb-2 text-xs font-semibold text-[var(--text-secondary)] uppercase">
              Admin
            </h3>
          )}
          {adminItems.map((item) => {
            const isActive = pathname === item.href || pathname.startsWith(item.href);

            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-6 px-3 py-2.5 rounded-lg transition-colors",
                  isActive
                    ? "bg-[var(--card-background)]"
                    : "hover:bg-[var(--card-background)]"
                )}
              >
                <item.icon className="w-6 h-6 flex-shrink-0" />
                {isOpen && (
                  <span className="text-sm font-medium truncate">
                    {item.label}
                  </span>
                )}
              </Link>
            );
          })}
        </div>
      </nav>
    </aside>
  );
}
