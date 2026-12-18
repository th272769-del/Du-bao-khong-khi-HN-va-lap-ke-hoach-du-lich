import type { TestPredictionRow } from './types'

const LEVELS = ['Tốt', 'Trung bình', 'Kém', 'Xấu', 'Rất xấu', 'Nguy hại']
// Match backend/app/domain/aqi.py: truncate concentration to one decimal first.
export function pm25Category(pm25: number): string {
  const x = Math.trunc(pm25 * 10)
  const limits = [90, 354, 554, 1254, 2254]
  const index = limits.findIndex((limit) => x <= limit)
  return LEVELS[index === -1 ? 5 : index]
}

export function completeDay(rows: TestPredictionRow[]): boolean {
  return rows.length === 24 && new Set(rows.map((row) => row.forecast_date)).size === 1 &&
    new Set(rows.map((row) => row.hour)).size === 24 &&
    rows.every((row) => Number.isInteger(row.hour) && row.hour >= 0 && row.hour < 24 && Number.isFinite(row.predicted_pm25) && row.predicted_pm25 >= 0)
}

// End is exclusive (20:00 means last eligible hour starts at 19:00).
// No observed PM2.5 is read by these recommendation functions.
export function rankHours(rows: TestPredictionRow[], start: number, end: number): TestPredictionRow[] {
  if (!completeDay(rows) || start < 0 || end > 24 || start >= end || !Number.isInteger(start) || !Number.isInteger(end)) return []
  return rows.filter((row) => row.hour >= start && row.hour < end)
    .sort((a,b) => a.predicted_pm25 - b.predicted_pm25 || a.hour - b.hour).slice(0,5)
}

export function bestTravelWindow(rows: TestPredictionRow[], start: number, end: number, duration: number) {
  if (!rankHours(rows, start, end).length || !Number.isInteger(duration) || duration < 1 || duration > end-start) return null
  const sorted = [...rows].sort((a,b) => a.hour-b.hour)
  let best: {start:number; end:number; mean:number} | null = null
  for (let h=start; h+duration<=end; h++) {
    const mean = sorted.slice(h,h+duration).reduce((sum,row)=>sum+row.predicted_pm25,0)/duration
    if (!best || mean < best.mean) best = {start:h,end:h+duration,mean}
  }
  return best
}

export function assessDaily(rows: TestPredictionRow[]) {
  const byDay = new Map<string,TestPredictionRow[]>()
  for (const row of rows) {
    if (!byDay.has(row.forecast_date)) byDay.set(row.forecast_date, [])
    byDay.get(row.forecast_date)!.push(row)
  }
  const full = LEVELS.map(()=>LEVELS.map(()=>0))
  let total=0, correct=0, allHours=0, chosenHours=0, overlap=0
  for (const day of byDay.values()) {
    if (!completeDay(day) || !day.every((row)=>Number.isFinite(row.actual_pm25) && row.actual_pm25>=0)) continue
    const meanActual=day.reduce((sum,row)=>sum+row.actual_pm25,0)/24
    const meanPredicted=day.reduce((sum,row)=>sum+row.predicted_pm25,0)/24
    const a=LEVELS.indexOf(pm25Category(meanActual)), p=LEVELS.indexOf(pm25Category(meanPredicted))
    full[a][p]++; total++; if(a===p)correct++
    const selected=rankHours(day,0,24)
    const optimal=new Set([...day].sort((a,b)=>a.actual_pm25-b.actual_pm25 || a.hour-b.hour).slice(0,5).map(row=>row.hour))
    allHours+=meanActual
    chosenHours+=selected.reduce((sum,row)=>sum+row.actual_pm25,0)/5
    overlap+=selected.filter(row=>optimal.has(row.hour)).length
  }
  const indices=LEVELS.map((_,i)=>i).filter(i=>full[i].some(n=>n>0)||full.some(row=>row[i]>0))
  const perClass=indices.map(i=>{
    const tp=full[i][i], support=full[i].reduce((a,b)=>a+b,0), predicted=full.reduce((s,row)=>s+row[i],0)
    const precision=predicted?tp/predicted:0, recall=support?tp/support:0
    return {label:LEVELS[i],support,precision,recall,f1:precision+recall?2*precision*recall/(precision+recall):0}
  })
  return {total,correct,labels:indices.map(i=>LEVELS[i]),matrix:indices.map(i=>indices.map(j=>full[i][j])),perClass,
    accuracy:total?correct/total:0,macroF1:perClass.length?perClass.reduce((s,item)=>s+item.f1,0)/perClass.length:0,
    majorityAccuracy:total?Math.max(...perClass.map(item=>item.support))/total:0,
    allHoursMean:total?allHours/total:0,chosenHoursMean:total?chosenHours/total:0,topOverlap:total?overlap/(total*5):0}
}
