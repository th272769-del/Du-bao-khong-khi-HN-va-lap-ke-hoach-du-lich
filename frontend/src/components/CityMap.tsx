import { MapContainer, Marker, Popup, TileLayer } from 'react-leaflet'
import type { LocationItem } from '../types'

interface CityMapProps {
  locations: LocationItem[]
}

export function CityMap({ locations }: CityMapProps) {
  const validLocations = locations.filter((item) => {
    const latitude = Number.parseFloat(String(item.latitude))
    const longitude = Number.parseFloat(String(item.longitude))
    return Number.isFinite(latitude) && Number.isFinite(longitude)
  })

  return (
    <div className="map-frame">
      <MapContainer center={[21.0285, 105.8542]} zoom={11} scrollWheelZoom={false}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {validLocations.map((location) => (
          <Marker key={location.id} position={[Number.parseFloat(String(location.latitude)), Number.parseFloat(String(location.longitude))]}>
            <Popup>
              <strong>{location.name}</strong>
              <br />{location.category}
              {location.address && <><br />{location.address}</>}
            </Popup>
          </Marker>
        ))}
      </MapContainer>
      {validLocations.length === 0 && (
        <div className="map-empty">
          <span className="map-empty-pin">⌖</span>
          <strong>Chưa có địa điểm để hiển thị</strong>
          <span>Thêm danh sách địa điểm vào Backend để hiện điểm đánh dấu.</span>
        </div>
      )}
      <div className="map-caption"><span className="map-legend-dot" /> Hà Nội <span>·</span> Bản đồ và tọa độ: OpenStreetMap</div>
    </div>
  )
}
