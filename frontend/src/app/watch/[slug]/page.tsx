"use client";

import { useEffect, useState, useRef } from "react";
import { useParams } from "next/navigation";
import { Layout } from "@/components/Layout";
import { VideoPlayer } from "@/components/VideoPlayer";
import { VideoCard } from "@/components/VideoCard";
import { videosApi } from "@/lib/api";
import type { VideoDetail, VideoSummary } from "@/lib/types";
import { formatViewCount, formatRelativeTime } from "@/lib/utils";

export default function WatchPage() {
  const params = useParams();
  const slug = params.slug as string;

  const [video, setVideo] = useState<VideoDetail | null>(null);
  const [relatedVideos, setRelatedVideos] = useState<VideoSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showFullDescription, setShowFullDescription] = useState(false);
  const hasTrackedView = useRef(false);

  useEffect(() => {
    if (slug) {
      loadVideo();
      loadRelatedVideos();
    }
  }, [slug]);

  const loadVideo = async () => {
    try {
      setLoading(true);
      const data = await videosApi.get(slug);
      setVideo(data);
      hasTrackedView.current = false;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load video");
    } finally {
      setLoading(false);
    }
  };

  const loadRelatedVideos = async () => {
    try {
      const response = await videosApi.list(1, 8);
      setRelatedVideos(response.videos.filter((v) => v.slug !== slug));
    } catch (err) {
      console.error("Failed to load related videos:", err);
    }
  };

  const handlePlay = async () => {
    if (video && !hasTrackedView.current) {
      hasTrackedView.current = true;
      try {
        await videosApi.trackView(video.id);
      } catch (err) {
        console.error("Failed to track view:", err);
      }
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

  if (error || !video) {
    return (
      <Layout>
        <div className="flex flex-col items-center justify-center h-64">
          <p className="text-red-500 mb-4">{error || "Video not found"}</p>
          <a
            href="/"
            className="px-4 py-2 bg-[var(--accent)] text-white rounded-lg hover:bg-[var(--accent-hover)] transition-colors"
          >
            Go Home
          </a>
        </div>
      </Layout>
    );
  }

  const description = video.description || "";
  const shouldTruncate = description.length > 200;
  const displayDescription =
    shouldTruncate && !showFullDescription
      ? description.slice(0, 200) + "..."
      : description;

  return (
    <Layout>
      <div className="flex flex-col lg:flex-row gap-6">
        {/* Main content */}
        <div className="flex-1 min-w-0">
          {/* Video Player */}
          {video.manifest_url ? (
            <VideoPlayer
              src={video.manifest_url}
              poster={video.thumbnail_url || undefined}
              onPlay={handlePlay}
            />
          ) : (
            <div className="aspect-video bg-[var(--card-background)] rounded-xl flex items-center justify-center">
              <p className="text-[var(--text-secondary)]">
                {video.status === "processing"
                  ? "Video is processing..."
                  : "Video not available"}
              </p>
            </div>
          )}

          {/* Video Info */}
          <div className="mt-4">
            <h1 className="text-xl font-semibold">{video.title}</h1>

            <div className="flex items-center gap-2 mt-2 text-sm text-[var(--text-secondary)]">
              <span>{formatViewCount(video.view_count)}</span>
              <span>•</span>
              <span>{formatRelativeTime(video.created_at)}</span>
            </div>

            {/* Tags */}
            {video.tags.length > 0 && (
              <div className="flex flex-wrap gap-2 mt-3">
                {video.tags.map((tag) => (
                  <a
                    key={tag.id}
                    href={`/?tag=${tag.slug}`}
                    className="px-3 py-1 text-sm bg-[var(--card-background)] rounded-full hover:bg-[var(--card-hover)] transition-colors"
                  >
                    #{tag.name}
                  </a>
                ))}
              </div>
            )}

            {/* Description */}
            {description && (
              <div className="mt-4 p-4 bg-[var(--card-background)] rounded-xl">
                <p className="text-sm whitespace-pre-wrap">{displayDescription}</p>
                {shouldTruncate && (
                  <button
                    onClick={() => setShowFullDescription(!showFullDescription)}
                    className="mt-2 text-sm text-blue-400 hover:text-blue-300"
                  >
                    {showFullDescription ? "Show less" : "Show more"}
                  </button>
                )}
              </div>
            )}

            {/* Quality info */}
            {video.qualities.length > 0 && (
              <div className="mt-4 text-xs text-[var(--text-secondary)]">
                Available in: {video.qualities.map((q) => q.quality).join(", ")}
              </div>
            )}
          </div>
        </div>

        {/* Related videos sidebar */}
        <div className="lg:w-80 xl:w-96 flex-shrink-0">
          <h2 className="font-semibold mb-4">Related Videos</h2>
          <div className="space-y-3">
            {relatedVideos.map((relatedVideo) => (
              <VideoCard
                key={relatedVideo.id}
                video={relatedVideo}
                layout="list"
              />
            ))}
          </div>
        </div>
      </div>
    </Layout>
  );
}
