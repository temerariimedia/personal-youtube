"use client";

interface MfaFormProps {
  code: string;
  error: string | null;
  loading: boolean;
  onCodeChange: (value: string) => void;
  onSubmit: (e: React.FormEvent) => void;
  onBack: () => void;
}

export function MfaForm({
  code,
  error,
  loading,
  onCodeChange,
  onSubmit,
  onBack,
}: MfaFormProps) {
  return (
    <div className="max-w-md mx-auto mt-20">
      <h1 className="text-2xl font-semibold text-center mb-8">
        Two-Factor Authentication
      </h1>

      <p className="text-center text-[var(--text-secondary)] mb-6">
        Enter the 6-digit code from your authenticator app
      </p>

      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <input
            type="text"
            value={code}
            onChange={(e) =>
              onCodeChange(e.target.value.replace(/\D/g, "").slice(0, 6))
            }
            placeholder="000000"
            className="w-full px-4 py-3 text-center text-2xl tracking-widest bg-[var(--card-background)] border border-[var(--border-color)] rounded-lg focus:outline-none focus:border-blue-500"
            maxLength={6}
            required
          />
        </div>

        {error && <p className="text-red-500 text-sm text-center">{error}</p>}

        <button
          type="submit"
          disabled={loading || code.length !== 6}
          className="w-full px-4 py-2 bg-[var(--accent)] text-white rounded-lg hover:bg-[var(--accent-hover)] transition-colors disabled:opacity-50"
        >
          {loading ? "Verifying..." : "Verify"}
        </button>

        <button
          type="button"
          onClick={onBack}
          className="w-full px-4 py-2 text-[var(--text-secondary)] hover:text-white transition-colors"
        >
          Back to login
        </button>
      </form>
    </div>
  );
}
