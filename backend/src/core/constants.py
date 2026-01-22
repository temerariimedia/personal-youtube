"""Centralized business constants and configuration."""

# Upload settings
CHUNK_SIZE = 5 * 1024 * 1024  # 5MB

ALLOWED_VIDEO_CONTENT_TYPES = frozenset({
    "video/mp4",
    "video/webm",
    "video/quicktime",
    "video/x-msvideo",
    "video/x-matroska",
})

# URL expiration times (seconds)
THUMBNAIL_URL_EXPIRY = 86400  # 24 hours
MANIFEST_URL_EXPIRY = 7200  # 2 hours
SIGNED_URL_DEFAULT_EXPIRY = 3600  # 1 hour

# Pagination defaults
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# Video processing
VIDEO_QUALITIES = ["360p", "720p", "1080p"]

QUALITY_PRESETS = {
    "360p": {
        "width": 640,
        "height": 360,
        "bitrate": "800k",
        "maxrate": "856k",
        "bufsize": "1200k",
        "audio_bitrate": "96k",
    },
    "720p": {
        "width": 1280,
        "height": 720,
        "bitrate": "2500k",
        "maxrate": "2675k",
        "bufsize": "3750k",
        "audio_bitrate": "128k",
    },
    "1080p": {
        "width": 1920,
        "height": 1080,
        "bitrate": "5000k",
        "maxrate": "5350k",
        "bufsize": "7500k",
        "audio_bitrate": "192k",
    },
}
