export interface HealthResponse {
  status: string
}

/** The Vite dev server proxies `/api` to the backend (see vite.config.ts). */
export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/health')
  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`)
  }
  return (await response.json()) as HealthResponse
}
