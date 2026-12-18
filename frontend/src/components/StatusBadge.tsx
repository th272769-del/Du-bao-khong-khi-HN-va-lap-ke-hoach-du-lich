interface StatusBadgeProps {
  category?: string | null
}

export function StatusBadge({ category }: StatusBadgeProps) {
  const tone = categoryTone(category)
  const label = category || 'Chưa có dữ liệu'
  return <span className={`status-badge tone-${tone}`}><span className="status-dot" />{label}</span>
}

export function categoryTone(category?: string | null): 'good' | 'moderate' | 'poor' | 'bad' | 'muted' {
  if (!category) return 'muted'
  if (category === 'Tốt') return 'good'
  if (category === 'Trung bình') return 'moderate'
  if (category === 'Kém') return 'poor'
  return 'bad'
}
