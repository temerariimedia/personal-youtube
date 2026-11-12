import type {
  LoginResponse,
  PlaylistDetail,
  PlaylistListResponse,
  SearchResponse,
  TokenResponse,
  UploadCompleteResponse,
  UploadInitiateResponse,
  VideoDetail,
  VideoListResponse,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

class ApiError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function fetchApi<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  // Cookies are sent automatically with credentials: "include"
  // No need to manually add Authorization header

  const response = await fetch(url, {
    ...options,
    headers,
    credentials: "include", // Include cookies in requests
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Unknown error" }));
    throw new ApiError(response.status, error.detail || "Request failed");
  }

  if (response.status === 204) {
    return {} as T;
  }

  return response.json();
}

// Video API
export const videosApi = {
  list: (page = 1, perPage = 20, tag?: string): Promise<VideoListResponse> => {
    const params = new URLSearchParams({
      page: String(page),
      per_page: String(perPage),
    });
    if (tag) params.set("tag", tag);
    return fetchApi(`/videos?${params}`);
  },

  get: (id: string): Promise<VideoDetail> => {
    return fetchApi(`/videos/${id}`);
  },

  trackView: (id: string): Promise<{ success: boolean; view_count: number }> => {
    return fetchApi(`/videos/${id}/view`, { method: "POST" });
  },
};

// Playlist API
export const playlistsApi = {
  list: (): Promise<PlaylistListResponse> => {
    return fetchApi("/playlists");
  },

  get: (id: string): Promise<PlaylistDetail> => {
    return fetchApi(`/playlists/${id}`);
  },
};

// Search API
export const searchApi = {
  search: (query: string, page = 1, perPage = 20): Promise<SearchResponse> => {
    const params = new URLSearchParams({
      q: query,
      page: String(page),
      per_page: String(perPage),
    });
    return fetchApi(`/search?${params}`);
  },
};

// Auth API
export const authApi = {
  login: (username: string, password: string): Promise<LoginResponse> => {
    return fetchApi("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  },

  verifyMfa: (mfaToken: string, code: string): Promise<{ success: boolean; message: string }> => {
    return fetchApi("/auth/verify-mfa", {
      method: "POST",
      body: JSON.stringify({ mfa_token: mfaToken, code }),
    });
  },

  refresh: (): Promise<{ success: boolean; message: string }> => {
    return fetchApi("/auth/refresh", {
      method: "POST",
    });
  },

  logout: (): Promise<{ success: boolean }> => {
    return fetchApi("/auth/logout", { method: "POST" });
  },

  me: (): Promise<{ username: string; authenticated: boolean }> => {
    return fetchApi("/auth/me", {
      method: "GET",
    });
  },
};

// Upload API
export const uploadApi = {
  initiate: (
    filename: string,
    fileSize: number,
    contentType: string
  ): Promise<UploadInitiateResponse> => {
    return fetchApi("/upload/initiate", {
      method: "POST",
      body: JSON.stringify({
        filename,
        file_size: fileSize,
        content_type: contentType,
      }),
    });
  },

  uploadChunk: async (
    uploadId: string,
    chunkNumber: number,
    chunk: Blob
  ): Promise<{ success: boolean; chunk_number: number }> => {
    // Step 1: Get presigned URL from API
    const urlResponse = await fetchApi<{ url: string; chunk_number: number }>(
      `/upload/${uploadId}/chunk/${chunkNumber}/url`,
      {
        method: "GET",
      }
    );

    const presignedUrl = urlResponse.url;

    // Step 2: Upload chunk directly to S3 using PUT
    const s3Response = await fetch(presignedUrl, {
      method: "PUT",
      body: chunk,
      headers: {
        "Content-Type": "application/octet-stream",
      },
    });

    if (!s3Response.ok) {
      throw new ApiError(s3Response.status, "S3 upload failed");
    }

    // Step 3: Get ETag from S3 response
    const etag = s3Response.headers.get("ETag");
    if (!etag) {
      throw new ApiError(500, "Missing ETag from S3 response");
    }

    // Step 4: Report ETag back to API
    const completeResponse = await fetchApi<{
      success: boolean;
      chunk_number: number;
      uploaded_chunks: number;
      total_chunks: number;
    }>(`/upload/${uploadId}/chunk/${chunkNumber}/complete`, {
      method: "POST",
      body: JSON.stringify({ etag: etag.replace(/"/g, "") }), // Remove quotes from ETag
    });

    return {
      success: completeResponse.success,
      chunk_number: completeResponse.chunk_number,
    };
  },

  complete: (
    uploadId: string,
    title: string,
    description?: string,
    tags?: string[]
  ): Promise<UploadCompleteResponse> => {
    return fetchApi(`/upload/${uploadId}/complete`, {
      method: "POST",
      body: JSON.stringify({ title, description, tags }),
    });
  },

  abort: (uploadId: string): Promise<{ success: boolean }> => {
    return fetchApi(`/upload/${uploadId}`, { method: "DELETE" });
  },
};

export { ApiError };
