/**
 * Client-side CDN selector for performance testing and failover.
 */

interface CDNPerformance {
  latency: number;
  status: "success" | "error";
  error?: string;
}

interface CDNRecommendation {
  primary: string;
  fallbacks: string[];
  region: string;
}

class CDNSelector {
  private testUrls: Map<string, string> = new Map();
  private performanceCache: Map<string, CDNPerformance> = new Map();
  private cacheExpiry = 5 * 60 * 1000; // 5 minutes

  /**
   * Test CDN performance by measuring latency to test endpoints.
   */
  async testCDNPerformance(
    cdnUrls: Record<string, string>
  ): Promise<Record<string, CDNPerformance>> {
    const results: Record<string, CDNPerformance> = {};

    const testPromises = Object.entries(cdnUrls).map(async ([name, url]) => {
      const cached = this.performanceCache.get(name);
      if (cached && Date.now() - (cached as any).timestamp < this.cacheExpiry) {
        return [name, cached];
      }

      const startTime = performance.now();
      try {
        const response = await fetch(url, {
          method: "HEAD",
          cache: "no-cache",
          signal: AbortSignal.timeout(5000), // 5 second timeout
        });

        const latency = performance.now() - startTime;

        const result: CDNPerformance = {
          latency,
          status: response.ok ? "success" : "error",
        };

        (result as any).timestamp = Date.now();
        this.performanceCache.set(name, result);

        return [name, result];
      } catch (error) {
        const latency = performance.now() - startTime;
        const result: CDNPerformance = {
          latency,
          status: "error",
          error: error instanceof Error ? error.message : "Unknown error",
        };

        (result as any).timestamp = Date.now();
        this.performanceCache.set(name, result);

        return [name, result];
      }
    });

    const testResults = await Promise.all(testPromises);

    for (const [name, result] of testResults) {
      results[name] = result as CDNPerformance;
    }

    return results;
  }

  /**
   * Select best CDN based on performance results.
   */
  selectBestCDN(
    performanceResults: Record<string, CDNPerformance>
  ): string | null {
    const successful = Object.entries(performanceResults).filter(
      ([, result]) => result.status === "success"
    );

    if (successful.length === 0) {
      return null;
    }

    // Select CDN with lowest latency
    const best = successful.reduce((best, current) => {
      const [, bestResult] = best;
      const [, currentResult] = current;
      return currentResult.latency < bestResult.latency ? current : best;
    });

    return best[0];
  }

  /**
   * Get CDN recommendations from server.
   */
  async getRecommendations(): Promise<CDNRecommendation> {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

    try {
      const response = await fetch(`${API_BASE}/cdn/recommendations`, {
        credentials: "include",
      });

      if (!response.ok) {
        throw new Error("Failed to get CDN recommendations");
      }

      return await response.json();
    } catch (error) {
      // Fallback to default
      return {
        primary: "cloudfront",
        fallbacks: [],
        region: "unknown",
      };
    }
  }

  /**
   * Test and select best CDN for video playback.
   */
  async selectCDNForVideo(videoId: string): Promise<string> {
    // Get recommendations from server
    const recommendations = await this.getRecommendations();

    // Test performance of primary and fallback CDNs
    const testUrls: Record<string, string> = {};

    // Add primary CDN test URL
    testUrls[recommendations.primary] = this.getTestUrl(
      recommendations.primary,
      videoId
    );

    // Add fallback CDN test URLs
    for (const fallback of recommendations.fallbacks) {
      testUrls[fallback] = this.getTestUrl(fallback, videoId);
    }

    // Test performance
    const performance = await this.testCDNPerformance(testUrls);

    // Select best CDN
    const bestCDN = this.selectBestCDN(performance) || recommendations.primary;

    return bestCDN;
  }

  /**
   * Get test URL for a CDN.
   */
  private getTestUrl(cdnName: string, videoId: string): string {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    return `${API_BASE}/cdn/test/${cdnName}?video_id=${videoId}`;
  }
}

export const cdnSelector = new CDNSelector();
