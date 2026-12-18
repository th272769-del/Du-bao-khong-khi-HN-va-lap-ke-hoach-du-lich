export type PageKey = 'forecast' | 'places' | 'model'

interface SidebarProps {
  page: PageKey
  onNavigate: (page: PageKey) => void
  onRefresh: () => void
  loading: boolean
}

const menu: Array<{ key: PageKey; label: string; icon: string }> = [
  { key: 'forecast', label: 'Dự báo trên tập Test', icon: '⌁' },
  { key: 'places', label: 'Lập kế hoạch du lịch', icon: '⌖' },
  { key: 'model', label: 'Đánh giá mô hình', icon: '▤' },
]

export function Sidebar({ page, onNavigate, onRefresh, loading }: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true"><span /></div>
        <div className="brand-copy">
          <strong>HANOI AIR</strong>
          <small>DỰ BÁO KHÔNG KHÍ · DU LỊCH NGOÀI TRỜI</small>
        </div>
      </div>

      <div className="sidebar-label">KHÔNG GIAN LÀM VIỆC</div>
      <nav className="side-nav" aria-label="Điều hướng chính">
        {menu.map((item) => (
          <button
            className={`nav-item ${page === item.key ? 'active' : ''}`}
            key={item.key}
            onClick={() => onNavigate(item.key)}
            type="button"
          >
            <span className="nav-icon" aria-hidden="true">{item.icon}</span>
            <span>{item.label}</span>
            {page === item.key && <span className="active-dot" />}
          </button>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <div className="sidebar-info">
          <span className="info-icon">i</span>
          <div>
            <strong>Phạm vi dữ liệu</strong>
            <p>PM2.5 tại trạm tham chiếu Hà Nội</p>
          </div>
        </div>
        <button className="sidebar-refresh" onClick={onRefresh} disabled={loading} type="button">
          <span className={loading ? 'refresh-spin' : ''}>↻</span>
          {loading ? 'Đang tải' : 'Tải lại kết quả'}
        </button>
        <div className="sidebar-footer">ĐỒ ÁN HỌC MÁY · HÀ NỘI</div>
      </div>
    </aside>
  )
}
