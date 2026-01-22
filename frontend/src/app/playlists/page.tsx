"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Layout } from "@/components/Layout";
import { playlistsApi } from "@/lib/api";
import type { PlaylistSummary } from "@/lib/types";
import { formatRelativeTime } from "@/lib/utils";

export default function PlaylistsPage() {
  const [playlists, setPlaylists] = useState<PlaylistSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadPlaylists();
  }, []);

  const loadPlaylists = async () => {
    try {
      setLoading(true);
      const response = await playlistsApi.list();
      setPlaylists(response.playlists);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load playlists");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Layout>
      <h1 className="text-2xl font-semibold mb-6">Playlists</h1>

      {loading && (
        <div className="flex items-center justify-center h-64">
          <div className="w-12 h-12 border-4 border-white/30 border-t-white rounded-full animate-spin" />
        </div>
      )}

      {error && (
        <div className="flex flex-col items-center justify-center h-64">
          <p className="text-red-500 mb-4">{error}</p>
          <button
            onClick={loadPlaylists}
            className="px-4 py-2 bg-[var(--accent)] text-white rounded-lg hover:bg-[var(--accent-hover)] transition-colors"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && playlists.length === 0 && (
        <div className="flex flex-col items-center justify-center h-64">
          <p className="text-[var(--text-secondary)]">No playlists found</p>
          <p className="text-sm text-[var(--text-secondary)] mt-2">
            Create a playlist to organize your videos
          </p>
        </div>
      )}

      {!loading && !error && playlists.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {playlists.map((playlist) => (
            <Link
              key={playlist.id}
              href={`/playlists/${playlist.slug}`}
              className="block group"
            >
              {/* Thumbnail */}
              <div className="relative aspect-video bg-[var(--card-background)] rounded-xl overflow-hidden">
                {playlist.thumbnail_url ? (
                  <Image
                    src={playlist.thumbnail_url}
                    alt={playlist.title}
                    fill
                    className="object-cover group-hover:scale-105 transition-transform duration-200"
                  />
                ) : (
                  <div className="absolute inset-0 flex items-center justify-center">
                    <span className="text-[var(--text-secondary)]">
                      No videos
                    </span>
                  </div>
                )}
                {/* Video count overlay */}
                <div className="absolute bottom-0 right-0 bg-black/80 px-2 py-1 m-2 rounded text-xs">
                  {playlist.video_count} {playlist.video_count === 1 ? "video" : "videos"}
                </div>
              </div>

              {/* Info */}
              <div className="mt-3">
                <h3 className="font-medium text-sm line-clamp-2 group-hover:text-blue-400 transition-colors">
                  {playlist.title}
                </h3>
                <p className="mt-1 text-xs text-[var(--text-secondary)]">
                  Created {formatRelativeTime(playlist.created_at)}
                </p>
              </div>
            </Link>
          ))}
        </div>
      )}
    </Layout>
  );
}
