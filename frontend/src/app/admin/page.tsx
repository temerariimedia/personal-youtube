"use client";

import { useEffect, useState } from "react";
import { Layout } from "@/components/Layout";
import { LoginForm } from "@/components/admin/LoginForm";
import { MfaForm } from "@/components/admin/MfaForm";
import { UploadForm } from "@/components/admin/UploadForm";
import { VideoList } from "@/components/admin/VideoList";
import { authApi, uploadApi, videosApi } from "@/lib/api";
import type { VideoSummary } from "@/lib/types";
import { LogOut } from "lucide-react";

type AuthState = "login" | "mfa" | "authenticated";

export default function AdminPage() {
  const [authState, setAuthState] = useState<AuthState>("login");
  const [mfaToken, setMfaToken] = useState<string | null>(null);

  // Login state
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [loginError, setLoginError] = useState<string | null>(null);
  const [loginLoading, setLoginLoading] = useState(false);

  // Videos state
  const [videos, setVideos] = useState<VideoSummary[]>([]);
  const [videosLoading, setVideosLoading] = useState(false);

  // Upload state
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadDescription, setUploadDescription] = useState("");
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  useEffect(() => {
    // Check authentication status via /auth/me endpoint
    const checkAuth = async () => {
      try {
        await authApi.me();
        setAuthState("authenticated");
        loadVideos();
      } catch {
        // Not authenticated, stay on login page
        setAuthState("login");
      }
    };
    checkAuth();
  }, []);

  const loadVideos = async () => {
    try {
      setVideosLoading(true);
      const response = await videosApi.list(1, 50);
      setVideos(response.videos);
    } catch (err) {
      console.error("Failed to load videos:", err);
    } finally {
      setVideosLoading(false);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError(null);
    setLoginLoading(true);

    try {
      const response = await authApi.login(username, password);
      if (response.requires_mfa && response.mfa_token) {
        setMfaToken(response.mfa_token);
        setAuthState("mfa");
      } else {
        setAuthState("authenticated");
        loadVideos();
      }
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoginLoading(false);
    }
  };

  const handleMfaVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError(null);
    setLoginLoading(true);

    try {
      if (!mfaToken) throw new Error("MFA token missing");
      await authApi.verifyMfa(mfaToken, mfaCode);
      // Cookies are set automatically by the server
      setAuthState("authenticated");
      loadVideos();
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "MFA verification failed");
    } finally {
      setLoginLoading(false);
    }
  };

  const handleLogout = async () => {
    try {
      await authApi.logout();
      // Cookies are cleared automatically by the server
    } catch {
      // Ignore logout errors
    }
    setAuthState("login");
    setUsername("");
    setPassword("");
    setMfaCode("");
    setMfaToken(null);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setUploadFile(file);
      if (!uploadTitle) {
        setUploadTitle(file.name.replace(/\.[^/.]+$/, ""));
      }
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile || !uploadTitle) return;

    setUploading(true);
    setUploadError(null);
    setUploadProgress(0);

    try {
      const initResponse = await uploadApi.initiate(
        uploadFile.name,
        uploadFile.size,
        uploadFile.type || "video/mp4"
      );

      const { upload_id, chunk_size, total_chunks } = initResponse;

      for (let i = 0; i < total_chunks; i++) {
        const start = i * chunk_size;
        const end = Math.min(start + chunk_size, uploadFile.size);
        const chunk = uploadFile.slice(start, end);
        await uploadApi.uploadChunk(upload_id, i + 1, chunk);
        setUploadProgress(Math.round(((i + 1) / total_chunks) * 100));
      }

      await uploadApi.complete(upload_id, uploadTitle, uploadDescription || undefined);

      setUploadFile(null);
      setUploadTitle("");
      setUploadDescription("");
      setUploadProgress(0);
      loadVideos();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  if (authState === "login") {
    return (
      <Layout>
        <LoginForm
          username={username}
          password={password}
          error={loginError}
          loading={loginLoading}
          onUsernameChange={setUsername}
          onPasswordChange={setPassword}
          onSubmit={handleLogin}
        />
      </Layout>
    );
  }

  if (authState === "mfa") {
    return (
      <Layout>
        <MfaForm
          code={mfaCode}
          error={loginError}
          loading={loginLoading}
          onCodeChange={setMfaCode}
          onSubmit={handleMfaVerify}
          onBack={() => {
            setAuthState("login");
            setMfaCode("");
            setMfaToken(null);
          }}
        />
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold">Admin Dashboard</h1>
        <button
          onClick={handleLogout}
          className="flex items-center gap-2 px-4 py-2 text-[var(--text-secondary)] hover:text-white transition-colors"
        >
          <LogOut className="w-5 h-5" />
          Logout
        </button>
      </div>

      <UploadForm
        file={uploadFile}
        title={uploadTitle}
        description={uploadDescription}
        progress={uploadProgress}
        uploading={uploading}
        error={uploadError}
        onFileChange={handleFileChange}
        onTitleChange={setUploadTitle}
        onDescriptionChange={setUploadDescription}
        onSubmit={handleUpload}
      />

      <div>
        <h2 className="text-lg font-semibold mb-4">All Videos</h2>
        <VideoList videos={videos} loading={videosLoading} />
      </div>
    </Layout>
  );
}
