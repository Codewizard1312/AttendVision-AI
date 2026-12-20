export const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  roles: string[];
  institution_id: string | null;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem("av_access_token");
}

function isTransientStatus(status: number): boolean {
  return status === 502 || status === 503 || status === 504;
}

export async function warmUpBackend(): Promise<void> {
  try {
    await fetch(`${API_BASE}/health`, { method: "GET", cache: "no-store" });
  } catch {
    // Best-effort silent wake-up ping for free-tier cold starts.
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${API_BASE}${normalizedPath}`;
  const maxAttempts = 2;
  let lastError: unknown = null;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 60_000);
    try {
      const res = await fetch(url, {
        ...options,
        headers,
        signal: options.signal ?? controller.signal,
      });
      clearTimeout(timer);

      if (!res.ok) {
        if (attempt < maxAttempts && isTransientStatus(res.status)) {
          await new Promise((r) => setTimeout(r, 2500));
          continue;
        }
        let msg = `Request failed (${res.status})`;
        try {
          const err = await res.json();
          msg = err?.error?.message || err?.detail || msg;
        } catch {
          // ignore parse failure
        }
        throw new ApiError(msg, res.status);
      }

      if (res.headers.get("content-type")?.includes("application/json")) {
        return (await res.json()) as T;
      }
      return (await res.blob()) as unknown as T;
    } catch (err) {
      clearTimeout(timer);
      if (err instanceof ApiError) throw err;
      lastError = err;
      if (attempt < maxAttempts) {
        await new Promise((r) => setTimeout(r, 2500));
        continue;
      }
    }
  }

  if (lastError instanceof DOMException && lastError.name === "AbortError") {
    throw new ApiError(
      "The backend server took too long to wake up (free-tier cold start). Please try again in a few seconds.",
      504
    );
  }
  throw new ApiError(
    "Unable to reach the AttendVision AI server. It may be waking up from sleep on the free tier or blocked by CORS — please wait 30–60 seconds and try again.",
    0
  );
}

export async function downloadReport(
  reportType: "attendance_summary" | "shortage_list",
  format: "csv" | "xlsx" | "pdf"
): Promise<void> {
  const blob = await apiFetch<Blob>("/reports/export", {
    method: "POST",
    body: JSON.stringify({ report_type: reportType, export_format: format }),
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${reportType}.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
