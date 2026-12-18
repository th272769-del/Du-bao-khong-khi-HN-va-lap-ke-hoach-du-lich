import type {
  ApiProblem,
  DashboardResponse,
  ForecastResponse,
  LocationsResponse,
  ModelEvaluation,
  RecommendationResponse,
} from './types'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '/api/v1').replace(/\/$/, '')

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      headers: { Accept: 'application/json' },
      signal,
    })
  } catch {
    throw new ApiError('Không kết nối được Backend. Hãy kiểm tra API đang chạy.', 0)
  }

  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as
      | { detail?: ApiProblem | string; message?: string }
      | null
    const detail = payload?.detail
    const message =
      typeof detail === 'object' && detail !== null
        ? detail.message
        : typeof detail === 'string'
          ? detail
          : payload?.message
    throw new ApiError(message ?? `Backend trả về lỗi ${response.status}.`, response.status)
  }

  return (await response.json()) as T
}

export const api = {
  health: (signal?: AbortSignal) => request<{ status: string }>('/health', signal),
  dashboard: (signal?: AbortSignal) => request<DashboardResponse>('/dashboard', signal),
  forecast: (signal?: AbortSignal) => request<ForecastResponse>('/forecast?hours=24', signal),
  locations: (signal?: AbortSignal) => request<LocationsResponse>('/locations', signal),
  evaluation: (signal?: AbortSignal) => request<ModelEvaluation>('/model/evaluation', signal),
  recommendations: (signal?: AbortSignal) => request<RecommendationResponse>('/recommendations', signal),
  testRecommendations: (forecastDate: string, signal?: AbortSignal) => request<RecommendationResponse>(`/recommendations/test?forecast_date=${encodeURIComponent(forecastDate)}`, signal),
}
