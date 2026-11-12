"use client";

import { useEffect, useRef, useState } from "react";
import Hls from "hls.js";

interface VideoPlayerProps {
  src: string;
  poster?: string;
  autoPlay?: boolean;
  onTimeUpdate?: (currentTime: number) => void;
  onEnded?: () => void;
  onPlay?: () => void;
}

interface QualityLevel {
  level: number;
  height: number;
  width: number;
  bitrate: number;
  name: string;
}

export function VideoPlayer({
  src,
  poster,
  autoPlay = false,
  onTimeUpdate,
  onEnded,
  onPlay,
}: VideoPlayerProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const hlsRef = useRef<Hls | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [availableQualities, setAvailableQualities] = useState<QualityLevel[]>([]);
  const [currentQuality, setCurrentQuality] = useState<number | null>(null);
  const [showQualityMenu, setShowQualityMenu] = useState(false);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !src) return;

    // Cleanup previous HLS instance
    if (hlsRef.current) {
      hlsRef.current.destroy();
      hlsRef.current = null;
    }

    setIsLoading(true);
    setError(null);

    // Check if the browser supports HLS natively (Safari)
    if (video.canPlayType("application/vnd.apple.mpegurl")) {
      video.src = src;
      video.addEventListener("loadedmetadata", () => {
        setIsLoading(false);
        if (autoPlay) {
          video.play().catch(console.error);
        }
      });
    } else if (Hls.isSupported()) {
      // Use HLS.js for other browsers
      const hls = new Hls({
        enableWorker: true,
        lowLatencyMode: false,
        backBufferLength: 90,
      });

      hlsRef.current = hls;

      hls.loadSource(src);
      hls.attachMedia(video);

      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        setIsLoading(false);
        
        // Extract available quality levels
        const levels: QualityLevel[] = hls.levels.map((level, index) => ({
          level: index,
          height: level.height || 0,
          width: level.width || 0,
          bitrate: level.bitrate || 0,
          name: level.height ? `${level.height}p` : "Auto",
        }));
        
        // Add "Auto" option
        levels.unshift({
          level: -1,
          height: 0,
          width: 0,
          bitrate: 0,
          name: "Auto",
        });
        
        setAvailableQualities(levels);
        setCurrentQuality(hls.currentLevel);
        
        if (autoPlay) {
          video.play().catch(console.error);
        }
      });
      
      hls.on(Hls.Events.LEVEL_SWITCHED, () => {
        setCurrentQuality(hls.currentLevel);
      });

      hls.on(Hls.Events.ERROR, (event, data) => {
        if (data.fatal) {
          switch (data.type) {
            case Hls.ErrorTypes.NETWORK_ERROR:
              // Try to recover from network error
              hls.startLoad();
              break;
            case Hls.ErrorTypes.MEDIA_ERROR:
              // Try to recover from media error
              hls.recoverMediaError();
              break;
            default:
              // Cannot recover
              setError("Failed to load video");
              hls.destroy();
              break;
          }
        }
      });
    } else {
      setError("Your browser does not support HLS video playback");
    }

    return () => {
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
    };
  }, [src, autoPlay]);

  const handleTimeUpdate = () => {
    if (videoRef.current && onTimeUpdate) {
      onTimeUpdate(videoRef.current.currentTime);
    }
  };

  const handleEnded = () => {
    if (onEnded) {
      onEnded();
    }
  };

  const handlePlay = () => {
    if (onPlay) {
      onPlay();
    }
  };

  const handleQualityChange = (level: number) => {
    if (hlsRef.current) {
      hlsRef.current.currentLevel = level;
      setCurrentQuality(level);
      setShowQualityMenu(false);
    }
  };

  const getCurrentQualityName = (): string => {
    if (currentQuality === null || currentQuality === -1) {
      return "Auto";
    }
    const quality = availableQualities.find((q) => q.level === currentQuality);
    return quality?.name || "Auto";
  };

  return (
    <div className="relative w-full aspect-video bg-black rounded-xl overflow-hidden">
      {isLoading && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/50 z-10">
          <div className="w-12 h-12 border-4 border-white/30 border-t-white rounded-full animate-spin" />
        </div>
      )}

      {error && (
        <div className="absolute inset-0 flex items-center justify-center bg-black z-10">
          <p className="text-red-500">{error}</p>
        </div>
      )}

      <video
        ref={videoRef}
        className="w-full h-full"
        poster={poster}
        controls
        playsInline
        onTimeUpdate={handleTimeUpdate}
        onEnded={handleEnded}
        onPlay={handlePlay}
      />

      {/* Quality Selector */}
      {availableQualities.length > 0 && (
        <div className="absolute bottom-16 right-4 z-20">
          <div className="relative">
            <button
              onClick={() => setShowQualityMenu(!showQualityMenu)}
              className="px-3 py-1.5 bg-black/70 hover:bg-black/90 text-white text-sm rounded backdrop-blur-sm transition-colors"
              aria-label="Quality selector"
            >
              Quality: {getCurrentQualityName()}
            </button>

            {showQualityMenu && (
              <div className="absolute bottom-full right-0 mb-2 bg-black/90 backdrop-blur-sm rounded overflow-hidden min-w-[120px] shadow-lg">
                {availableQualities.map((quality) => (
                  <button
                    key={quality.level}
                    onClick={() => handleQualityChange(quality.level)}
                    className={`w-full px-4 py-2 text-left text-sm text-white hover:bg-white/10 transition-colors ${
                      currentQuality === quality.level
                        ? "bg-white/20 font-semibold"
                        : ""
                    }`}
                  >
                    {quality.name}
                    {quality.height > 0 && (
                      <span className="text-xs text-white/60 ml-2">
                        ({Math.round(quality.bitrate / 1000)}k)
                      </span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
