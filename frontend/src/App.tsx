import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { api, ApiError } from './api'
import { Sidebar, type PageKey } from './components/Sidebar'
import { StatusBadge } from './components/StatusBadge'
import { assessDaily, bestTravelWindow, completeDay, rankHours } from './analysis'
import type { ModelEvaluation, RecommendationResponse, TestPredictionRow } from './types'

const PmChart = lazy(() => import('./components/PmChart').then((module) => ({ default: module.PmChart })))
const EvaluationChart = lazy(() => import('./components/EvaluationChart').then((module) => ({ default: module.EvaluationChart })))
const PAGE_TITLES: Record<PageKey, { title: string; eyebrow: string }> = {
  forecast: { title: 'Dự báo trên tập Test', eyebrow: 'DỰ BÁO 24 GIỜ · DỮ LIỆU LỊCH SỬ' },
  places: { title: 'Lập kế hoạch du lịch ngoài trời', eyebrow: 'GỢI Ý THEO DỰ BÁO · DỮ LIỆU KIỂM THỬ' },
  model: { title: 'Đánh giá mô hình', eyebrow: 'KẾT QUẢ KIỂM THỬ HỌC MÁY' },
}

function formatDate(value?: string | null, includeTime = true) {
  if (!value) return 'Chưa có dữ liệu'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Không xác định'
  return new Intl.DateTimeFormat('vi-VN', {
    day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'Asia/Ho_Chi_Minh',
    ...(includeTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  }).format(date)
}

function number(value?: number | null, digits = 1) {
  return value == null || !Number.isFinite(value) ? '—' : value.toLocaleString('vi-VN', { maximumFractionDigits: digits })
}

export default function App() {
  const [page, setPage] = useState<PageKey>('forecast')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [evaluation, setEvaluation] = useState<ModelEvaluation | null>(null)
  const [selectedDate, setSelectedDate] = useState('')
  const [revision, setRevision] = useState(0)
  const [recommendations, setRecommendations] = useState<RecommendationResponse | null>(null)
  const [recommendationError, setRecommendationError] = useState('')
  const [recommendationLoading, setRecommendationLoading] = useState(false)
  const refresh = useCallback(async () => {
    setLoading(true); setError('')
    const [ev] = await Promise.allSettled([api.evaluation()])
    if (ev.status === 'fulfilled') setEvaluation(ev.value)
    else { setEvaluation(null); setError(ev.reason instanceof ApiError ? ev.reason.message : 'Không tải được kết quả Test.') }
    setRevision((value) => value + 1)
    setLoading(false)
  }, [])
  useEffect(() => { void refresh() }, [refresh])
  const rows = evaluation?.test_predictions ?? []
  const dates = Array.from(new Set(rows.map((row) => row.forecast_date))).sort()
  const activeDate = dates.includes(selectedDate) ? selectedDate : dates[0] ?? ''
  const selectedRows = rows.filter((row) => row.forecast_date === activeDate).sort((a, b) => a.hour - b.hour)
  useEffect(() => {
    setRecommendations(null); setRecommendationError('')
    if (!activeDate) { setRecommendationLoading(false); return }
    const controller = new AbortController()
    setRecommendationLoading(true)
    api.testRecommendations(activeDate, controller.signal)
      .then((result) => { if (!controller.signal.aborted) setRecommendations(result) })
      .catch((err: unknown) => { if (!controller.signal.aborted) setRecommendationError(err instanceof ApiError ? err.message : 'Không tải được tư vấn.') })
      .finally(() => { if (!controller.signal.aborted) setRecommendationLoading(false) })
    return () => controller.abort()
  }, [activeDate, revision])
  const current = recommendations?.forecast_date === activeDate ? recommendations : null
  const pageInfo = PAGE_TITLES[page]
  const dateProps = { dates, activeDate, onDate: setSelectedDate }
  const dayProps = { rows: selectedRows, recommendations: current, loading: recommendationLoading, error: recommendationError }
  return (
    <div className="app-shell">
      <Sidebar page={page} onNavigate={setPage} onRefresh={() => void refresh()} loading={loading} />
      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumbs"><span>Hanoi Air</span><span>/</span><strong>{pageInfo.title}</strong></div>
          <div className="topbar-right">
            <div className={`connection-pill connection-${loading ? 'loading' : error ? 'offline' : 'ready'}`}><span />{loading ? 'Đang tải' : error ? 'Chưa tải được dữ liệu' : 'Dữ liệu kiểm thử'}</div>
            {page !== 'model' && activeDate && <div className="date-chip">Ngày kiểm thử: {activeDate}</div>}
          </div>
        </header>
        <div className="page-content">
          <div className="page-heading"><div><div className="eyebrow">{pageInfo.eyebrow}</div><h1>{pageInfo.title}</h1><p className="page-subtitle">PM2.5 Hà Nội · Kết quả lịch sử trong tập Test để đánh giá mô hình, không phải dự báo hiện tại.</p></div></div>
          {error && <div className="notice notice-offline" role="alert"><div><strong>Không tải được dữ liệu</strong><p>{error}</p></div></div>}
          {page !== 'model' && <DateSelector {...dateProps} />}
          {page === 'forecast' && <ForecastPage {...dayProps} onTravel={() => setPage('places')} />}
          {page === 'places' && <PlacesPage {...dayProps} />}
          {page === 'model' && <ModelPage evaluation={evaluation} />}
          <footer className="page-footer"><span>Đồ án dự báo chất lượng không khí Hà Nội</span><span>PM2.5 · µg/m³</span></footer>
        </div>
      </main>
    </div>
  )
}

function DateSelector({ dates, activeDate, onDate }: { dates: string[]; activeDate: string; onDate: (value: string) => void }) {
  const index = dates.indexOf(activeDate)
  return <section className="surface table-panel">
    <div className="section-heading"><div><h2>Ngày trong tập Test</h2><p>Chọn ngày lịch sử; lựa chọn này cũng áp dụng cho trang lập kế hoạch du lịch.</p></div><label className="date-filter">Ngày<select value={activeDate} onChange={(event) => onDate(event.target.value)} disabled={!dates.length}>{dates.length ? dates.map((day) => <option key={day}>{day}</option>) : <option value="">Chưa có dữ liệu</option>}</select></label></div>
    <div className="forecast-day-controls"><button type="button" disabled={index <= 0} onClick={() => onDate(dates[index - 1])}>← Ngày trước</button><span>{index >= 0 ? `${index + 1}/${dates.length} ngày` : 'Chưa có ngày Test'}</span><button type="button" disabled={index < 0 || index >= dates.length - 1} onClick={() => onDate(dates[index + 1])}>Ngày tiếp theo →</button></div>
  </section>
}

type DayProps = { rows: TestPredictionRow[]; recommendations: RecommendationResponse | null; loading: boolean; error: string }
function DayStatus({ loading, error }: Pick<DayProps, 'loading' | 'error'>) {
  return <>{loading && <p className="fine-print" role="status">Đang tải thông tin ngày dự báo…</p>}{error && <div className="notice notice-info" role="alert"><div><strong>Chưa tải được tư vấn/AQI</strong><p>{error}</p></div></div>}</>
}

function ForecastPage({ rows, recommendations, loading, error, onTravel }: DayProps & { onTravel: () => void }) {
  const valid = completeDay(rows)
  const day = rows[0]?.forecast_date
  return <>
    <DayStatus loading={loading} error={error} />
    {!valid ? <div className="surface table-panel inline-empty">Chưa có đủ 24 giá trị dự báo cho ngày này.</div> : <>
      <section className="metric-row">
        <MetricCard label="PM2.5 trung bình ngày" value={number(rows.reduce((sum, row) => sum + row.predicted_pm25, 0) / 24, 3)} unit="µg/m³" detail="Trung bình 24 đầu ra Random Forest" icon="≈" />
        <MetricCard label="AQI tham khảo · 24 giờ" value={number(recommendations?.daily_aqi_estimated, 0)} unit="" detail="EPA 2024 · chỉ xét PM2.5" icon="A" tone="green" />
        <article className="surface metric-card"><div className="metric-head">Mức chất lượng không khí</div><div className="quality-result">{recommendations ? <StatusBadge category={recommendations.daily_category_estimated} /> : '—'}</div><div className="metric-detail">Mức dự báo theo PM2.5 trung bình ngày</div></article>
      </section>
      <section className="surface chart-panel large-chart-panel"><div className="section-heading"><div><h2>PM2.5 dự báo trong 24 giờ · {day}</h2><p>00:00–23:00 (giờ Hà Nội)</p></div></div><div className="large-chart"><Suspense fallback={<div className="chart-loading" />}><PmChart points={rows.map(({datetime, predicted_pm25}) => ({datetime, predicted_pm25}))} /></Suspense></div><p className="chart-footnote">Mốc phát hành dự báo: {formatDate(rows[0].forecast_origin)}.</p></section>
      {recommendations && <div className="notice notice-info"><div><strong>Nhận xét ngày dự báo</strong><p>{recommendations.activity_outlook}</p></div></div>}
      <button className="primary-button travel-link" type="button" onClick={onTravel}>Xem khung giờ tham quan →</button>
      <details className="surface table-panel detail-panel"><summary>Xem 24 giá trị PM2.5 dự báo</summary><div className="table-scroll"><table><thead><tr><th>Giờ Hà Nội</th><th>PM2.5 dự báo (µg/m³)</th></tr></thead><tbody>{rows.map((row) => <tr key={row.datetime}><td>{hourText(row.hour)}</td><td>{number(row.predicted_pm25, 3)}</td></tr>)}</tbody></table></div></details>
    </>}
    <p className="fine-print">AQI tham khảo chỉ tính từ PM2.5 trung bình 24 giờ; không phải VN_AQI chính thức hoặc AQI đầy đủ các chất ô nhiễm.</p>
  </>
}

function hourText(hour: number) { return `${String(hour).padStart(2, '0')}:00` }
function PlacesPage({ rows, recommendations, loading, error }: DayProps) {
  const [start, setStart] = useState(6)
  const [end, setEnd] = useState(20)
  const [duration, setDuration] = useState(3)
  const valid = completeDay(rows)
  const ranked = valid ? rankHours(rows, start, end) : []
  const window = valid ? bestTravelWindow(rows, start, end, duration) : null
  return <>
    <DayStatus loading={loading} error={error} />
    {recommendations && <div className="notice notice-info"><div><strong>{recommendations.daily_category_estimated} · AQI tham khảo {recommendations.daily_aqi_estimated}</strong><p>{recommendations.activity_outlook}</p></div></div>}
    <section className="surface table-panel">
      <div className="section-heading"><div><h2>Khoảng thời gian tham quan</h2><p>Chọn khoảng giờ theo lịch trình của bạn (giờ Hà Nội).</p></div></div>
      <div className="travel-filters">
        <label className="date-filter">Từ<select value={start} onChange={(e) => setStart(Number(e.target.value))}>{Array.from({length:24}, (_,h) => <option key={h} value={h}>{hourText(h)}</option>)}</select></label>
        <label className="date-filter">Đến (không gồm giờ kết thúc)<select value={end} onChange={(e) => setEnd(Number(e.target.value))}>{Array.from({length:24}, (_,h) => <option key={h+1} value={h+1}>{hourText(h+1)}</option>)}</select></label>
        <label className="date-filter">Thời lượng liên tục<select value={duration} onChange={(e) => setDuration(Number(e.target.value))}>{Array.from({length:24}, (_,h) => <option key={h+1} value={h+1}>{h+1} giờ</option>)}</select></label>
      </div>
      {start >= end ? <p className="inline-empty" role="alert">Giờ kết thúc phải sau giờ bắt đầu.</p> : !valid ? <p className="inline-empty">Chưa đủ 24 giá trị dự báo.</p> : <>
        <h3>Top {ranked.length} giờ có PM2.5 dự báo thấp nhất trong khoảng chọn</h3>
        <div className="table-scroll"><table><thead><tr><th>Thứ tự</th><th>Khung giờ</th><th>PM2.5 dự báo (µg/m³)</th></tr></thead><tbody>{ranked.map((row, i) => <tr key={row.datetime}><td>{i+1}</td><td>{hourText(row.hour)} – {hourText(row.hour+1)}</td><td>{number(row.predicted_pm25, 3)}</td></tr>)}</tbody></table></div>
        <p className="fine-print">Xếp hạng theo PM2.5 dự báo, không dùng PM2.5 thực tế. Các giờ Top có thể không liên tiếp.</p>
        <div className="travel-window"><h3>Khoảng tham quan liên tục có PM2.5 dự báo trung bình thấp nhất</h3>{window ? <><strong>{hourText(window.start)} – {hourText(window.end)}</strong><p>{duration} giờ · PM2.5 trung bình dự báo {number(window.mean, 3)} µg/m³</p></> : <p role="status">Thời lượng vượt quá khoảng giờ đã chọn. Hãy chọn thời lượng ngắn hơn.</p>}</div>
      </>}
      <p className="fine-print">PM2.5 thấp hơn chỉ mang tính tương đối, không bảo đảm an toàn. Kiểm tra chất lượng không khí cập nhật trước khi đi.</p>
    </section>
    {recommendations && <>
      <section className="surface itinerary-panel"><div className="section-heading"><div><h2>Gợi ý hoạt động</h2><p>Dựa trên AQI tham khảo trung bình ngày</p></div></div><div className="activity-grid">{recommendations.activities.map((activity) => <article className={`activity-card activity-${activity.status}`} key={activity.name}><div><strong>{activity.name}</strong><span>{activityStatusLabel(activity.status)}</span></div><p>{activity.reason}</p></article>)}</div></section>
      {recommendations.indoor_alternatives.length > 0 && <section className="surface itinerary-panel"><h2>Phương án trong nhà</h2><ul className="alternative-list">{recommendations.indoor_alternatives.map((activity) => <li key={activity}>{activity}</li>)}</ul></section>}
      <p className="fine-print">{recommendations.disclaimer}</p>
    </>}
  </>
}

function ClassificationPanel({ evaluation }: { evaluation: ModelEvaluation | null }) {
  const result = assessDaily(evaluation?.test_predictions ?? [])
  if (!result.total) return <section className="surface table-panel"><h2>Đánh giá mức chất lượng không khí</h2><p className="inline-empty">Chưa có ngày Test đủ 24 cặp dự báo – thực tế.</p></section>
  return <section className="surface table-panel"><div className="section-heading"><div><h2>Đánh giá mức chất lượng không khí</h2><p>Quy đổi PM2.5 trung bình ngày theo ngưỡng EPA 2024; {result.total} ngày Test hợp lệ.</p></div></div>
    <div className="metric-row classification-metrics"><MetricCard label="Accuracy" value={number(result.accuracy*100, 2)} unit="%" detail={`${result.correct}/${result.total} ngày đúng mức`} icon="✓" /><MetricCard label="Macro F1" value={number(result.macroF1, 4)} unit="" detail="Trung bình các lớp xuất hiện" icon="F" /><MetricCard label="Baseline lớp đa số" value={number(result.majorityAccuracy*100, 2)} unit="%" detail="Luôn dự báo lớp thực tế phổ biến nhất" icon="≈" /></div>
    <h3>Ma trận nhầm lẫn · Hàng: thực tế; cột: dự báo</h3><div className="table-scroll"><table className="confusion-table"><thead><tr><th>Thực tế / Dự báo</th>{result.labels.map((label) => <th key={label}>{label}</th>)}</tr></thead><tbody>{result.labels.map((label, i) => <tr key={label}><th>{label}</th>{result.matrix[i].map((count, j) => <td key={j} className={i===j ? 'matrix-diagonal' : ''}>{count}</td>)}</tr>)}</tbody></table></div>
    <details className="detail-panel"><summary>Precision, Recall và F1 theo mức</summary><div className="table-scroll"><table><thead><tr><th>Mức</th><th>Precision</th><th>Recall</th><th>F1</th><th>Số ngày thực tế</th></tr></thead><tbody>{result.perClass.map((item) => <tr key={item.label}><td>{item.label}</td><td>{number(item.precision,4)}</td><td>{number(item.recall,4)}</td><td>{number(item.f1,4)}</td><td>{item.support}</td></tr>)}</tbody></table></div></details>
    <p className="fine-print">Mức không xuất hiện ở cả dự báo lẫn thực tế không đưa vào Macro F1. Chỉ số không xác định được quy ước bằng 0. Không thể đánh giá khả năng nhận diện mức không có mẫu thực tế.</p>
    <details className="detail-panel"><summary>Hiệu quả Top 5 giờ trên tập Test</summary><p>PM2.5 thực tế trung bình toàn ngày: {number(result.allHoursMean,3)} µg/m³; tại Top 5 giờ mô hình chọn trong 24 giờ: {number(result.chosenHoursMean,3)} µg/m³; tỷ lệ trùng Top 5 giờ thực tế thấp nhất: {number(result.topOverlap*100,2)}%.</p><p className="fine-print">Đánh giá ngoại tuyến Top 5 toàn ngày, không phải kết quả cho từng bộ lọc thời gian hay thời lượng. Quan trắc chỉ dùng để chấm điểm.</p></details>
  </section>
}

function activityStatusLabel(status: string) {
  const labels: Record<string, string> = { consider: 'Có thể cân nhắc', caution: 'Cần thận trọng', limit: 'Nên hạn chế', prefer: 'Ưu tiên cân nhắc', optional: 'Tùy chọn' }
  return labels[status] ?? 'Tham khảo'
}

function ModelPage({ evaluation }: { evaluation: ModelEvaluation | null }) {
  const rows = evaluation?.test_predictions ?? evaluation?.test_prediction_preview ?? []
  const dates = Array.from(new Set(rows.map((row) => row.forecast_date))).sort()
  const [selectedDate, setSelectedDate] = useState('')
  const activeDate = dates.includes(selectedDate) ? selectedDate : dates[0] ?? ''
  const selectedRows = rows.filter((row) => row.forecast_date === activeDate).sort((a,b) => a.hour-b.hour)
  const daily = evaluation?.forecast_24h
  const selectedDayMetrics = daily?.by_day?.find((item) => item.forecast_date === activeDate)
  const metrics = evaluation?.metrics
  const baseline = evaluation?.baseline_metrics
  const available = Boolean(evaluation?.available && metrics)
  const split = evaluation?.split_rows
  const splitLabel = split
    ? `Train ${number(split.train / (split.train + split.validation + split.test) * 100)}% · Validation ${number(split.validation / (split.train + split.validation + split.test) * 100)}% · Test ${number(split.test / (split.train + split.validation + split.test) * 100)}%`
    : 'Chưa có thông tin chia tập'
  return (
    <>
      <p className="fine-print">Đánh giá cuốn chiếu: quan trắc ngày mục tiêu chỉ dùng để chấm điểm, không dùng làm đầu vào dự báo.</p>
      {!available && <div className="notice notice-info"><span className="notice-icon">i</span><div><strong>Chưa có kết quả đánh giá tập Test</strong><p>{evaluation?.note ?? 'Hãy chạy quy trình huấn luyện và đánh giá để tạo artifacts thực tế.'}</p></div></div>}
      <section className="info-grid surface model-info">
        <InfoCell label="Mô hình" value={evaluation?.model_name ?? 'Random Forest'} />
        <InfoCell label="Tập dữ liệu" value={`Test · ${splitLabel}`} />
        <InfoCell label="Số ngày dự báo" value={daily?.forecast_origins?.toLocaleString('vi-VN') ?? '—'} />
        <InfoCell label="Số giờ được chấm điểm" value={evaluation?.test_samples?.toLocaleString('vi-VN') ?? '—'} />
        <InfoCell label="Khoảng đánh giá" value={evaluation?.test_period_start ? `${formatDate(evaluation.test_period_start, false)} – ${formatDate(evaluation.test_period_end, false)}` : '—'} />
        <InfoCell label="Horizon" value="24 giờ · H+1 đến H+24" />
        <InfoCell label="Artifact hiện hành fit đến" value={formatDate(evaluation?.trained_through, false)} />
        <InfoCell label="Số mẫu fit artifact" value={evaluation?.deployment_fit_rows?.toLocaleString('vi-VN') ?? '—'} />
        <InfoCell label="Mô hình chấm Test fit đến" value={formatDate(evaluation?.test_evaluation_trained_through, false)} />
        <InfoCell label="Số mẫu fit mô hình chấm Test" value={evaluation?.test_evaluation_fit_rows?.toLocaleString('vi-VN') ?? '—'} />
        <InfoCell label="Mốc quan trắc cuối" value={formatDate(evaluation?.source_data_through)} />
      </section>
      <p className="fine-print">Test được chấm bằng mô hình fit trên Train+Validation. Sau khi chốt điểm Test, artifact triển khai được fit lại trên toàn bộ ngày hợp lệ; vì vậy điểm Test không phải đánh giá độc lập của artifact triển khai sau refit.</p>
      <section className="metric-row model-metrics">
        <MetricCard label="MAE" value={number(metrics?.mae, 3)} unit="µg/m³" detail="Sai số tuyệt đối trung bình trên Test" icon="∿" />
        <MetricCard label="RMSE" value={number(metrics?.rmse, 3)} unit="µg/m³" detail="Nhạy hơn với sai số lớn" icon="√" tone="green" />
        <MetricCard label="R²" value={number(metrics?.r2, 3)} unit="" detail="Mức độ giải thích biến thiên" icon="R" tone="blue" />
      </section>
      <section className="surface table-panel">
        <div className="section-heading"><div><h2>Random Forest và baseline trên cùng tập Test</h2><p>Persistence giữ nguyên giá trị PM2.5 cuối cùng quan trắc trước mỗi cửa sổ dự báo</p></div></div>
        <div className="table-scroll"><table><thead><tr><th>Mô hình</th><th>MAE ↓</th><th>RMSE ↓</th><th>R² ↑</th></tr></thead><tbody>
          {available && <tr><td><strong>Random Forest</strong></td><td>{number(metrics?.mae, 3)}</td><td>{number(metrics?.rmse, 3)}</td><td>{number(metrics?.r2, 3)}</td></tr>}
          {available && baseline && <tr><td>Persistence</td><td>{number(baseline.mae, 3)}</td><td>{number(baseline.rmse, 3)}</td><td>{number(baseline.r2, 3)}</td></tr>}
        </tbody></table></div>
      </section>
      <ClassificationPanel evaluation={evaluation} />
      <section className="surface table-panel">
        <div className="section-heading"><div><h2>Dự báo và sai số theo từng giờ</h2><p>Chọn một ngày dự báo trong Test để xem 24 mốc thực tế và dự báo</p></div>
          <label className="date-filter">Ngày Test<select value={activeDate} onChange={(event) => setSelectedDate(event.target.value)} disabled={!dates.length}>{dates.length ? dates.map((date) => <option key={date} value={date}>{date}</option>) : <option value="">Chưa có dữ liệu</option>}</select></label>
        </div>
        {selectedRows.length ? <>
          <Suspense fallback={<div className="chart-loading" />}><EvaluationChart rows={selectedRows} horizons={daily?.by_horizon ?? []} /></Suspense>
          {selectedDayMetrics && <section className="metric-row day-metrics">
            <MetricCard label={`MAE ngày ${activeDate}`} value={number(selectedDayMetrics.model_metrics.mae, 3)} unit="µg/m³" detail="Tính trên 24 cặp dự báo–thực tế của ngày" icon="∿" />
            <MetricCard label={`RMSE ngày ${activeDate}`} value={number(selectedDayMetrics.model_metrics.rmse, 3)} unit="µg/m³" detail="Tính trên 24 cặp dự báo–thực tế của ngày" icon="√" tone="green" />
          </section>}
          <details className="detail-panel"><summary>Xem bảng sai số H+1 đến H+24 và 24 cặp dự báo – thực tế</summary>
          <div className="table-scroll"><table><thead><tr><th>Horizon</th><th>RF MAE</th><th>RF RMSE</th><th>RF R²</th><th>Persistence MAE</th><th>Persistence RMSE</th><th>Persistence R²</th></tr></thead><tbody>
            {(daily?.by_horizon ?? []).map((item) => <tr key={item.hour_ahead}><td>H+{item.hour_ahead}</td><td>{number(item.model_metrics.mae, 3)}</td><td>{number(item.model_metrics.rmse, 3)}</td><td>{number(item.model_metrics.r2, 3)}</td><td>{number(item.baseline_metrics.mae, 3)}</td><td>{number(item.baseline_metrics.rmse, 3)}</td><td>{number(item.baseline_metrics.r2, 3)}</td></tr>)}
          </tbody></table></div>
          <div className="table-scroll"><table><thead><tr><th>Thời điểm</th><th>Horizon</th><th>PM2.5 thực tế</th><th>PM2.5 dự báo</th><th>Sai số</th></tr></thead><tbody>
            {selectedRows.map((row) => <tr key={row.datetime}><td>{formatDate(row.datetime)}</td><td>H+{row.hour + 1}</td><td>{number(row.actual_pm25, 3)}</td><td>{number(row.predicted_pm25, 3)}</td><td>{number(row.error_pm25, 3)}</td></tr>)}
          </tbody></table></div>
          </details>
        </> : <div className="inline-empty">Không có dự báo Test để hiển thị.</div>}
      </section>
      <details className="surface table-panel detail-panel"><summary>Chi tiết lựa chọn cấu hình trên Validation</summary>
        <div className="section-heading"><div><h2>So sánh cấu hình trên Validation</h2><p>Đánh giá dự báo ngày kế tiếp theo đúng 24 giờ 00:00–23:00; thứ hạng dùng MAE, RMSE và R²</p></div></div>
        {evaluation?.validation_tuning?.length ? <div className="table-scroll"><table><thead><tr><th>Cấu hình</th><th>MAE ↓</th><th>RMSE ↓</th><th>R² ↑</th><th>Tổng hạng</th></tr></thead><tbody>
          {evaluation.validation_tuning.map((item) => <tr key={item.model_name}><td><strong>{item.model_name}{item.rank_sum === Math.min(...evaluation.validation_tuning!.map((row) => row.rank_sum)) ? ' · được chọn' : ''}</strong><small>{JSON.stringify(item.params)}</small></td><td>{number(item.validation_24h_metrics.mae, 3)}</td><td>{number(item.validation_24h_metrics.rmse, 3)}</td><td>{number(item.validation_24h_metrics.r2, 3)}</td><td>{item.rank_sum}</td></tr>)}
        </tbody></table></div> : <div className="inline-empty">Chưa có kết quả so sánh Validation theo 24 giờ.</div>}
      </details>
      {evaluation?.data_quality && <details className="surface table-panel detail-panel"><summary>Chi tiết chất lượng dữ liệu</summary><p>CSV có {evaluation.data_quality.source_rows.toLocaleString('vi-VN')} dòng, {evaluation.data_quality.source_columns} cột. Tạo được {evaluation.data_quality.daily_samples_kept.toLocaleString('vi-VN')} mẫu ngày có đủ 24 giờ hợp lệ; loại {evaluation.data_quality.forecast_days_excluded.toLocaleString('vi-VN')} ngày không đạt điều kiện ({Object.entries(evaluation.data_quality.forecast_days_excluded_by_reason ?? {}).map(([reason, count]) => `${reason}: ${count}`).join('; ') || 'chưa có phân rã nguyên nhân trong artifact'}). Có {evaluation.data_quality.timestamp_gap_count} khoảng trống thời gian (tổng {evaluation.data_quality.missing_hour_slots.toLocaleString('vi-VN')} giờ); khoảng trống dài nhất {number(evaluation.data_quality.longest_gap_hours)} giờ. Giữ lại {evaluation.data_quality.pm25_over_150_retained} giá trị PM2.5 trên 150 µg/m³ để không tự ý bỏ điểm cao. {evaluation.data_quality.sample_definition} {evaluation.data_quality.history_fill_policy}</p></details>}
    </>
  )
}

function MetricCard({ label, value, unit, detail, icon, tone = 'default' }: { label: string; value: string; unit: string; detail?: string; icon: string; tone?: string }) {
  return <article className="surface metric-card"><div className="metric-head"><span>{label}</span><span className={`metric-icon metric-${tone}`}>{icon}</span></div><div className="metric-value">{value}<small>{unit}</small></div>{detail && <div className="metric-detail">{detail}</div>}</article>
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return <div className="info-cell"><span>{label}</span><strong>{value}</strong></div>
}
