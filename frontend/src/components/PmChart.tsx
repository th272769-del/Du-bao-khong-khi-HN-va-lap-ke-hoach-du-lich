import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ForecastPoint } from '../types'

interface PmChartProps {
  points: ForecastPoint[]
  compact?: boolean
}

function timeLabel(value: string) {
  return new Intl.DateTimeFormat('vi-VN', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(value))
}

export function PmChart({ points, compact = false }: PmChartProps) {
  if (!points.length) return <ChartEmpty />

  const data = points.map((point) => ({ ...point, time: timeLabel(point.datetime) }))
  const average = points.reduce((sum, point) => sum + point.predicted_pm25, 0) / points.length

  return (
    <div className={`chart-wrap ${compact ? 'chart-compact' : ''}`}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 12, right: 12, left: -18, bottom: 0 }}>
          <CartesianGrid stroke="#e9eeee" strokeDasharray="3 5" vertical={false} />
          <XAxis dataKey="time" tickLine={false} axisLine={false} tick={{ fill: '#8a9899', fontSize: 11 }} interval="preserveStartEnd" />
          <YAxis tickLine={false} axisLine={false} tick={{ fill: '#8a9899', fontSize: 11 }} width={42} />
          <Tooltip
            labelFormatter={(_, payload) => payload?.[0]?.payload?.datetime ? new Date(payload[0].payload.datetime).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }) : ''}
            formatter={(value) => [`${Number(value).toFixed(1)} µg/m³`, 'PM2.5 dự báo']}
            contentStyle={{ border: '1px solid #e5ecea', borderRadius: 10, fontSize: 12, boxShadow: '0 8px 24px #183c3814' }}
          />
          {!compact && <ReferenceLine y={average} stroke="#9ab7ae" strokeDasharray="5 5" />}
          <Line
            type="monotone"
            dataKey="predicted_pm25"
            name="PM2.5"
            stroke="#198c73"
            strokeWidth={2.5}
            dot={compact ? false : { r: 3, strokeWidth: 2, fill: '#fff' }}
            activeDot={{ r: 5, fill: '#198c73', stroke: '#fff', strokeWidth: 2 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

function ChartEmpty() {
  return <div className="empty-chart"><span>⌁</span><strong>Chưa có dữ liệu biểu đồ</strong><small>Kết quả sẽ hiện sau khi Backend có dữ liệu và mô hình.</small></div>
}
