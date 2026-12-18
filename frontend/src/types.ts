export interface DataWindow {
  latest_observation_at: string | null
  forecast_origin_at: string | null
}

export interface LatestMeasurement {
  observed_at: string
  pm25: number
}

export interface DashboardResponse {
  generated_at: string
  data_window: DataWindow
  forecast_date: string
  data_status: 'recent' | 'historical'
  data_age_hours: number
  forecast_available: boolean
  available_history_hours: number
  forecast_unavailable_reason: string | null
  latest_measurement: LatestMeasurement | null
  message: string
}

export interface Forecast24hEvaluation {
  available: boolean
  reason?: string
  horizon_hours?: number
  forecast_origins?: number
  test_samples?: number
  test_period_start?: string
  test_period_end?: string
  model_metrics?: Record<string, number>
  baseline_metrics?: Record<string, number>
  baseline_name?: string
  forecast_alignment?: string
  weather_policy?: string
  by_horizon?: Array<{
    hour_ahead: number
    model_metrics: Record<string, number>
    baseline_metrics: Record<string, number>
  }>
  by_day?: Array<{
    forecast_date: string
    hours_scored: number
    model_metrics: Record<string, number>
    baseline_metrics: Record<string, number>
  }>
}

export interface TestPredictionRow {
  forecast_date: string
  forecast_origin: string
  datetime: string
  hour: number
  actual_pm25: number
  predicted_pm25: number
  error_pm25: number
}

export interface ForecastPoint {
  datetime: string
  predicted_pm25: number
}

export interface ForecastResponse {
  generated_at: string
  forecast_date: string
  horizon_hours: number
  unit: string
  data_window: DataWindow
  weather_assumption: string
  aqi_method_note: string
  outdoor_guidance: string
  summary: {
    mean_pm25: number
    mean_aqi_estimated: number
    mean_aqi_category_estimated: string
    min_pm25: number
    min_at: string
    max_pm25: number
    max_at: string
    lowest_forecast_hours: string[]
  }
  points: ForecastPoint[]
}

export interface LocationItem {
  id: string | number
  name: string
  category: string
  latitude: number
  longitude: number
  address?: string
}

export interface LocationsResponse {
  items: LocationItem[]
  count: number
}

export interface ModelEvaluation {
  available: boolean
  model_name?: string | null
  trained_through?: string | null
  test_evaluation_trained_through?: string | null
  test_evaluation_fit_rows?: number | null
  deployment_fit_rows?: number | null
  deployment_fit_policy?: string | null
  source_data_through?: string | null
  test_period_start?: string | null
  test_period_end?: string | null
  test_samples?: number | null
  split_policy?: string | null
  split_rows?: { train: number; validation: number; test: number } | null
  metrics?: Record<string, number> | null
  baseline_metrics?: Record<string, number> | null
  forecast_24h?: Forecast24hEvaluation | null
  validation_tuning?: Array<{
    model_name: string
    params: Record<string, number | string | null>
    validation_24h_metrics: Record<string, number>
    validation_24h_forecast_origins: number
    validation_24h_test_samples: number
    metric_ranks: Record<string, number>
    rank_sum: number
  }> | null
  selected_params?: Record<string, number | string | null> | null
  test_prediction_preview?: TestPredictionRow[] | null
  test_predictions?: TestPredictionRow[] | null
  prediction_file?: string | null
  data_quality?: {
    source_rows: number
    source_columns: number
    source_start: string
    source_end: string
    daily_samples_kept: number
    forecast_days_excluded: number
    forecast_days_excluded_by_reason?: Record<string, number>
    forecast_days_excluded_details?: Array<{
      forecast_date: string
      reason: string
      target_observed_hours: number
      history_observed_hours: number
    }>
    sample_definition: string
    history_fill_policy: string
    timestamp_gap_count: number
    missing_hour_slots: number
    gaps_over_2_missing_hours: number
    gaps_over_24_hours: number
    longest_gap_hours: number
    pm25_over_150_retained: number
  } | null
  note: string
}

export interface RecommendationResponse {
  generated_at: string
  forecast_date: string
  scope: string
  data_window: DataWindow
  daily_pm25: number
  daily_aqi_estimated: number
  daily_category_estimated: string
  activity_outlook: string
  activities: Array<{ name: string; status: 'consider' | 'caution' | 'limit' | 'prefer' | 'optional'; reason: string }>
  indoor_alternatives: string[]
  message: string
  disclaimer: string
  lower_pm25_hours: Array<{
    rank: number
    datetime: string
    predicted_pm25: number
    pm25_index_estimated: number
    pm25_category_estimated: string
  }>
}

export interface ApiProblem {
  code: string
  message: string
}
