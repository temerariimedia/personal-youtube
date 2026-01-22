// API Response Types

export interface Tag {
  id: string;
  name: string;
  slug: string;
}

export interface VideoQuality {
  id: string;
  quality: string;
  width: number;
  height: number;
  bitrate: number;
}

export interface VideoSummary {
  id: string;
  title: string;
  slug: string;
  thumbnail_url: string | null;
  duration: number | null;
  view_count: number;
  status: string;
  created_at: string;
}

export interface VideoDetail extends VideoSummary {
  description: string | null;
  manifest_url: string | null;
  tags: Tag[];
  qualities: VideoQuality[];
  is_public: boolean;
  published_at: string | null;
  updated_at: string;
}

export interface VideoListResponse {
  videos: VideoSummary[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

export interface PlaylistSummary {
  id: string;
  title: string;
  slug: string;
  video_count: number;
  thumbnail_url: string | null;
  created_at: string;
}

export interface PlaylistVideoItem {
  position: number;
  video: VideoSummary;
}

export interface PlaylistDetail extends PlaylistSummary {
  description: string | null;
  videos: PlaylistVideoItem[];
  updated_at: string;
}

export interface PlaylistListResponse {
  playlists: PlaylistSummary[];
  total: number;
}

export interface SearchResponse {
  query: string;
  results: VideoSummary[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

// Auth Types
export interface LoginResponse {
  requires_mfa: boolean;
  mfa_token: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

// Upload Types
export interface UploadInitiateResponse {
  upload_id: string;
  video_id: string;
  chunk_size: number;
  total_chunks: number;
}

export interface UploadCompleteResponse {
  success: boolean;
  video_id: string;
  status: string;
}
