"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Image from "next/image";
import Link from "next/link";
import { Layout } from "@/components/Layout";
import { VideoCard } from "@/components/VideoCard";
import { playlistsApi } from "@/lib/api";
import type { PlaylistDetail } from "@/lib/types";
import { formatRelativeTime } from "@/lib/utils";
import { Play } from "lucide-react";

export default function PlaylistDetailPage() {
  const params = useParams();
  const slug = params.slug as string;

  const [playlist, setPlaylist] = useState<PlaylistDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (slug) {
      loadPlaylist();
    }
  }, [slug]);

  const loadPlaylist = async () => {
    try {
      setLoading(true);
      const data = await playlistsApi.get(slug);
      setPlaylist(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load playlist");
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-64">
          <div className="w-12 h-12 border-4 border-white/30 border-t-white rounded-full animate-spin" />
        </div>
      </Layout>
    );
  }

  if (error || !playlist) {
    return (
      <Layout>
        <div className="flex flex-col items-center justify-center h-64">
          <p className="text-red-500 mb-4">{error || "Playlist not found"}</p>
          <Link
            href="/playlists"
            className="px-4 py-2 bg-[var(--accent)] text-white rounded-lg hover:bg-[var(--accent-hover)] transition-colors"
          >
            Back to Playlists
          </Link>
        </div>
      </Layout>
    );
  }

  const firstVideo = playlist.videos[0]?.video;

  return (
    <Layout>
      <div className="flex flex-col lg:flex-row gap-6">
        {/* Playlist info sidebar */}
        <div className="lg:w-80 flex-shrink-0">
          <div className="sticky top-20 bg-gradient-to-b from-[var(--card-background)] to-transparent rounded-xl p-4">
            {/* Thumbnail */}
            <div className="relative aspect-video bg-[var(--card-hover)] rounded-lg overflow-hidden mb-4">
              {playlist.thumbnail_url ? (
                <Image
                  src={playlist.thumbnail_url}
                  alt={playlist.title}
                  fill
                  className="object-cover"
                />
              ) : (
                <div className="absolute inset-0 flex items-center justify-center">
                  <span className="text-[var(--text-secondary)]">
                    No thumbnail
                  </span>
                </div>
              )}
            </div>

            {/* Title and info */}
            <h1 className="text-xl font-semibold">{playlist.title}</h1>

            <div className="mt-2 text-sm text-[var(--text-secondary)]">
              <p>
                {playlist.video_count}{" "}
                {playlist.video_count === 1 ? "video" : "videos"}
              </p>
              <p>Updated {formatRelativeTime(playlist.updated_at)}</p>
            </div>

            {playlist.description && (
              <p className="mt-4 text-sm text-[var(--text-secondary)]">
                {playlist.description}
              </p>
            )}

            {/* Play all button */}
            {firstVideo && (
              <Link
                href={`/watch/${firstVideo.slug}`}
                className="mt-4 flex items-center justify-center gap-2 w-full px-4 py-2 bg-white text-black rounded-full font-medium hover:bg-gray-200 transition-colors"
              >
                <Play className="w-5 h-5" />
                Play All
              </Link>
            )}
          </div>
        </div>

        {/* Video list */}
        <div className="flex-1 min-w-0">
          {playlist.videos.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-64">
              <p className="text-[var(--text-secondary)]">
                No videos in this playlist
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {playlist.videos.map((item, index) => (
                <div key={item.video.id} className="flex items-center gap-4">
                  <span className="w-6 text-center text-sm text-[var(--text-secondary)]">
                    {index + 1}
                  </span>
                  <div className="flex-1">
                    <VideoCard video={item.video} layout="list" />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}
