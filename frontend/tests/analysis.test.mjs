import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import ts from 'typescript'
const source = readFileSync(new URL('../src/analysis.ts', import.meta.url), 'utf8')
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const { assessDaily, bestTravelWindow, completeDay, rankHours, pm25Category } = await import('data:text/javascript;base64,' + Buffer.from(compiled).toString('base64'))
const evaluation = JSON.parse(readFileSync(new URL('../../backend/artifacts/evaluation.json', import.meta.url), 'utf8'))
const rows = evaluation.test_predictions
const day = rows.filter(row => row.forecast_date === rows[0].forecast_date)
test('EPA category boundaries', () => {
  for (const [value, label] of [[9.09,'Tốt'],[9.1,'Trung bình'],[35.49,'Trung bình'],[35.5,'Kém'],[55.5,'Xấu'],[125.5,'Rất xấu'],[225.5,'Nguy hại']]) assert.equal(pm25Category(value), label)
})
test('Complete days and duplicate hours', () => {
  assert(completeDay(day)); assert(!completeDay(day.slice(1))); assert(!completeDay([...day.slice(1),day[1]]))
})
test('Time range, short range, invalid range', () => {
  const top = rankHours(day,6,20)
  assert.equal(top.length,5); assert(top.every(row=>row.hour>=6&&row.hour<20)); assert.equal(rankHours(day,6,8).length,2); assert.equal(rankHours(day,20,6).length,0)
})
test('Optimal contiguous window; reject impossible duration', () => {
  assert.equal(bestTravelWindow(day,6,8,3),null)
  const window = bestTravelWindow(day,6,20,3)
  assert(window.start>=6 && window.end<=20 && window.end-window.start===3)
  assert.equal(window.mean,Math.min(...Array.from({length:12},(_,i)=>day.filter(row=>row.hour>=i+6&&row.hour<i+9).reduce((sum,row)=>sum+row.predicted_pm25,0)/3)))
})
test('Recommendations do not use observations', () => {
  const changed=day.map(row=>({...row,actual_pm25:9999}))
  assert.deepEqual(rankHours(day,6,20).map(row=>row.hour),rankHours(changed,6,20).map(row=>row.hour)); assert.deepEqual(bestTravelWindow(day,6,20,3),bestTravelWindow(changed,6,20,3))
})


test('Classification on the original saved Test artifact', () => {
  const result = assessDaily(rows)

  assert.equal(result.total, 73)
  assert.equal(result.correct, 61)

  assert.deepEqual(result.matrix, [
    [0, 2, 0],
    [0, 54, 7],
    [0, 3, 7]
  ])

  assert(
    Math.abs(result.macroF1 - 0.49444444444444446) < 1e-10
  )

  assert(
    Math.abs(result.topOverlap - 0.3643835616438356) < 1e-10
  )
})


