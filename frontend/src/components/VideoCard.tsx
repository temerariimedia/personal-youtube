"use client";

import Image from "next/image";
import Link from "next/link";
import type { VideoSummary } from "@/lib/types";
import { formatDuration, formatViewCount, formatRelativeTime } from "@/lib/utils";

interface VideoCardProps {
  video: VideoSummary;
  layout?: "grid" | "list";
}

export function VideoCard({ video, layout = "grid" }: VideoCardProps) {
  if (layout === "list") {
    return (
      <Link
        href={`/watch/${video.slug}`}
        className="flex gap-4 group"
      >
        {/* Thumbnail */}
        <div className="relative flex-shrink-0 w-40 sm:w-60 aspect-video bg-[var(--card-background)] rounded-lg overflow-hidden">
          {video.thumbnail_url ? (
            <Image
              src={video.thumbnail_url}
              alt={video.title}
              fill
              className="object-cover group-hover:scale-105 transition-transform duration-200"
            />
          ) : (
            <div className="absolute inset-0 flex items-center justify-center">
              <span className="text-[var(--text-secondary)]">No thumbnail</span>
            </div>
          )}
          {video.duration && (
            <span className="absolute bottom-1 right-1 px-1 py-0.5 text-xs font-medium bg-black/80 rounded">
              {formatDuration(video.duration)}
            </span>
          )}
        </div>

        {/* Info */}
        <div className="flex-1 min-w-0 py-1">
          <h3 className="font-medium text-sm sm:text-base line-clamp-2 group-hover:text-blue-400 transition-colors">
            {video.title}
          </h3>
          <p className="mt-1 text-xs sm:text-sm text-[var(--text-secondary)]">
            {formatViewCount(video.view_count)} • {formatRelativeTime(video.created_at)}
          </p>
        </div>
      </Link>
    );
  }

  return (
    <Link
      href={`/watch/${video.slug}`}
      className="block group"
    >
      {/* Thumbnail */}
      <div className="relative aspect-video bg-[var(--card-background)] rounded-xl overflow-hidden">
        {video.thumbnail_url ? (
          <Image
            src={video.thumbnail_url}
            alt={video.title}
            fill
            className="object-cover group-hover:scale-105 transition-transform duration-200"
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center">
            <span className="text-[var(--text-secondary)]">No thumbnail</span>
          </div>
        )}
        {video.duration && (
          <span className="absolute bottom-2 right-2 px-1.5 py-0.5 text-xs font-medium bg-black/80 rounded">
            {formatDuration(video.duration)}
          </span>
        )}
      </div>

      {/* Info */}
      <div className="mt-3">
        <h3 className="font-medium text-sm line-clamp-2 group-hover:text-blue-400 transition-colors">
          {video.title}
        </h3>
        <p className="mt-1 text-xs text-[var(--text-secondary)]">
          {formatViewCount(video.view_count)} • {formatRelativeTime(video.created_at)}
        </p>
      </div>
    </Link>
  );
}
