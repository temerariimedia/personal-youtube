"use client";

import { Upload } from "lucide-react";

interface UploadFormProps {
  file: File | null;
  title: string;
  description: string;
  progress: number;
  uploading: boolean;
  error: string | null;
  onFileChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onTitleChange: (value: string) => void;
  onDescriptionChange: (value: string) => void;
  onSubmit: (e: React.FormEvent) => void;
}

export function UploadForm({
  file,
  title,
  description,
  progress,
  uploading,
  error,
  onFileChange,
  onTitleChange,
  onDescriptionChange,
  onSubmit,
}: UploadFormProps) {
  return (
    <div className="bg-[var(--card-background)] rounded-xl p-6 mb-8">
      <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
        <Upload className="w-5 h-5" />
        Upload Video
      </h2>

      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">Video File</label>
          <input
            type="file"
            accept="video/*"
            onChange={onFileChange}
            className="w-full px-4 py-2 bg-[var(--background)] border border-[var(--border-color)] rounded-lg focus:outline-none focus:border-blue-500"
            disabled={uploading}
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">Title</label>
          <input
            type="text"
            value={title}
            onChange={(e) => onTitleChange(e.target.value)}
            className="w-full px-4 py-2 bg-[var(--background)] border border-[var(--border-color)] rounded-lg focus:outline-none focus:border-blue-500"
            required
            disabled={uploading}
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">
            Description (optional)
          </label>
          <textarea
            value={description}
            onChange={(e) => onDescriptionChange(e.target.value)}
            rows={3}
            className="w-full px-4 py-2 bg-[var(--background)] border border-[var(--border-color)] rounded-lg focus:outline-none focus:border-blue-500 resize-none"
            disabled={uploading}
          />
        </div>

        {uploading && (
          <div className="space-y-2">
            <div className="flex justify-between text-sm">
              <span>Uploading...</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 bg-[var(--background)] rounded-full overflow-hidden">
              <div
                className="h-full bg-blue-500 transition-all duration-300"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}

        {error && <p className="text-red-500 text-sm">{error}</p>}

        <button
          type="submit"
          disabled={uploading || !file || !title}
          className="px-6 py-2 bg-[var(--accent)] text-white rounded-lg hover:bg-[var(--accent-hover)] transition-colors disabled:opacity-50"
        >
          {uploading ? "Uploading..." : "Upload"}
        </button>
      </form>
    </div>
  );
}
