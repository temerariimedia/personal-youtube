"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { Layout } from "@/components/Layout";
import { VideoCard } from "@/components/VideoCard";
import { searchApi } from "@/lib/api";
import type { VideoSummary } from "@/lib/types";

function SearchContent() {
  const searchParams = useSearchParams();
  const query = searchParams.get("q") || "";

  const [results, setResults] = useState<VideoSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);

  useEffect(() => {
    if (query) {
      performSearch();
    }
  }, [query, page]);

  const performSearch = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await searchApi.search(query, page, 20);
      setResults(response.results);
      setTotal(response.total);
      setTotalPages(response.pages);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setLoading(false);
    }
  };

  if (!query) {
    return (
      <Layout>
        <div className="flex flex-col items-center justify-center h-64">
          <p className="text-[var(--text-secondary)]">
            Enter a search query to find videos
          </p>
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold">
          Search results for &quot;{query}&quot;
        </h1>
        {!loading && (
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            {total} {total === 1 ? "result" : "results"} found
          </p>
        )}
      </div>

      {loading && (
        <div className="flex items-center justify-center h-64">
          <div className="w-12 h-12 border-4 border-white/30 border-t-white rounded-full animate-spin" />
        </div>
      )}

      {error && (
        <div className="flex flex-col items-center justify-center h-64">
          <p className="text-red-500 mb-4">{error}</p>
          <button
            onClick={performSearch}
            className="px-4 py-2 bg-[var(--accent)] text-white rounded-lg hover:bg-[var(--accent-hover)] transition-colors"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && results.length === 0 && (
        <div className="flex flex-col items-center justify-center h-64">
          <p className="text-[var(--text-secondary)]">
            No videos found for &quot;{query}&quot;
          </p>
          <p className="text-sm text-[var(--text-secondary)] mt-2">
            Try different keywords
          </p>
        </div>
      )}

      {!loading && !error && results.length > 0 && (
        <>
          <div className="space-y-4">
            {results.map((video) => (
              <VideoCard key={video.id} video={video} layout="list" />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex justify-center gap-2 mt-8">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="px-4 py-2 bg-[var(--card-background)] rounded-lg hover:bg-[var(--card-hover)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Previous
              </button>
              <span className="px-4 py-2">
                Page {page} of {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="px-4 py-2 bg-[var(--card-background)] rounded-lg hover:bg-[var(--card-hover)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </Layout>
  );
}

export default function SearchPage() {
  return (
    <Suspense
      fallback={
        <Layout>
          <div className="flex items-center justify-center h-64">
            <div className="w-12 h-12 border-4 border-white/30 border-t-white rounded-full animate-spin" />
          </div>
        </Layout>
      }
    >
      <SearchContent />
    </Suspense>
  );
}
