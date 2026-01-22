"use client";

import { Eye, Clock } from "lucide-react";
import type { VideoSummary } from "@/lib/types";
import { formatDuration, formatViewCount, formatRelativeTime } from "@/lib/utils";

interface VideoListProps {
  videos: VideoSummary[];
  loading: boolean;
}

function getStatusClasses(status: string): string {
  switch (status) {
    case "ready":
      return "bg-green-500/20 text-green-400";
    case "processing":
      return "bg-yellow-500/20 text-yellow-400";
    case "failed":
      return "bg-red-500/20 text-red-400";
    default:
      return "bg-gray-500/20 text-gray-400";
  }
}

export function VideoList({ videos, loading }: VideoListProps) {
  if (loading) {
    return (
      <div className="flex items-center justify-center h-32">
        <div className="w-8 h-8 border-4 border-white/30 border-t-white rounded-full animate-spin" />
      </div>
    );
  }

  if (videos.length === 0) {
    return (
      <p className="text-[var(--text-secondary)]">No videos uploaded yet</p>
    );
  }

  return (
    <div className="space-y-2">
      {videos.map((video) => (
        <div
          key={video.id}
          className="flex items-center gap-4 p-4 bg-[var(--card-background)] rounded-lg"
        >
          {/* Thumbnail */}
          <div className="w-32 h-20 bg-[var(--card-hover)] rounded overflow-hidden flex-shrink-0">
            {video.thumbnail_url ? (
              <img
                src={video.thumbnail_url}
                alt={video.title}
                className="w-full h-full object-cover"
              />
            ) : (
              <div className="w-full h-full flex items-center justify-center text-xs text-[var(--text-secondary)]">
                No thumbnail
              </div>
            )}
          </div>

          {/* Info */}
          <div className="flex-1 min-w-0">
            <h3 className="font-medium truncate">{video.title}</h3>
            <div className="flex items-center gap-4 mt-1 text-sm text-[var(--text-secondary)]">
              <span className="flex items-center gap-1">
                <Eye className="w-4 h-4" />
                {formatViewCount(video.view_count)}
              </span>
              <span className="flex items-center gap-1">
                <Clock className="w-4 h-4" />
                {formatDuration(video.duration)}
              </span>
              <span>{formatRelativeTime(video.created_at)}</span>
            </div>
          </div>

          {/* Status */}
          <span className={`px-2 py-1 text-xs rounded ${getStatusClasses(video.status)}`}>
            {video.status}
          </span>
        </div>
      ))}
    </div>
  );
}
