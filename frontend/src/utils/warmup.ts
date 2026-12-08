const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  "http://localhost:8000/api/v1";

export function warmupBackendHealth(): void {
  const healthUrl = API_BASE_URL.replace(/\/api\/v1\/?$/, "") + "/api/health";
  fetch(healthUrl, { method: "GET" }).catch(() => undefined);
}
