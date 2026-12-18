import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Forecast24hEvaluation, TestPredictionRow } from '../types'

export function EvaluationChart({ rows, horizons, showHorizonSummary = true }: { rows: TestPredictionRow[]; horizons: NonNullable<Forecast24hEvaluation['by_horizon']>; showHorizonSummary?: boolean }) {
  if (!rows.length) return null
  const data = rows.map((row) => ({ ...row, time: new Intl.DateTimeFormat('vi-VN', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(row.datetime)) }))
  const horizonData = horizons.map((item) => ({
    horizon: `H+${item.hour_ahead}`,
    modelMae: item.model_metrics.mae,
    baselineMae: item.baseline_metrics.mae,
  }))
  return (
    <div className="evaluation-charts">
      <div className="evaluation-chart-block">
        <h3>PM2.5 thực tế và dự báo · {rows[0].forecast_date}</h3>
        <div className="evaluation-chart">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 12, right: 16, left: -16, bottom: 4 }}>
              <CartesianGrid stroke="#e9eeee" strokeDasharray="3 5" vertical={false} />
              <XAxis dataKey="time" tickLine={false} axisLine={false} />
              <YAxis tickLine={false} axisLine={false} width={54} unit=" µg/m³" />
              <Tooltip labelFormatter={(_, payload) => payload?.[0]?.payload?.datetime ? new Date(payload[0].payload.datetime).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }) : ''} formatter={(value) => [`${Number(value).toFixed(2)} µg/m³`]} />
              <Legend />
              <Line type="monotone" dataKey="actual_pm25" name="Thực tế" stroke="#557a9e" dot={false} strokeWidth={1.8} />
              <Line type="monotone" dataKey="predicted_pm25" name="Dự báo" stroke="#198c73" dot={false} strokeWidth={1.8} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
      {showHorizonSummary && <div className="evaluation-chart-block">
        <h3>MAE theo horizon trên toàn Test</h3>
        <div className="evaluation-chart evaluation-error-chart">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={horizonData} margin={{ top: 12, right: 16, left: -16, bottom: 4 }}>
              <CartesianGrid stroke="#e9eeee" strokeDasharray="3 5" vertical={false} />
              <XAxis dataKey="horizon" tickLine={false} axisLine={false} interval={0} angle={-45} textAnchor="end" height={52} />
              <YAxis tickLine={false} axisLine={false} width={54} unit=" µg/m³" />
              <Tooltip formatter={(value) => [`${Number(value).toFixed(2)} µg/m³`]} />
              <Legend />
              <Bar dataKey="modelMae" name="Random Forest MAE" fill="#198c73" />
              <Bar dataKey="baselineMae" name="Persistence MAE" fill="#b77b43" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>}
      <p className="fine-print">{showHorizonSummary ? 'Biểu đồ đường dùng 24 giờ của ngày được chọn. Biểu đồ cột tổng hợp MAE H+1–H+24 trên toàn bộ tập Test.' : 'Đường xanh lá là PM2.5 dự báo; đường xanh dương là PM2.5 thực tế dùng để đối chiếu.'}</p>
    </div>
  )
}
