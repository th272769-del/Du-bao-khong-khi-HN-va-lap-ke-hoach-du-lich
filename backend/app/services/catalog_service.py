from app.repositories.file_repository import JsonFileRepository, LocationCsvRepository
from app.core.exceptions import InvalidDataError, ResourceUnavailableError


class CatalogService:
    def __init__(self, locations: LocationCsvRepository, evaluation: JsonFileRepository) -> None:
        self._locations = locations
        self._evaluation = evaluation

    def locations(self) -> list[dict]:
        return self._locations.load()

    def evaluation(self) -> dict:
        try:
            result = self._evaluation.load()
        except (InvalidDataError, ResourceUnavailableError):
            return {
                "available": False,
                "note": "Chưa có tệp đánh giá mô hình. Hãy tạo evaluation.json sau khi huấn luyện và đánh giá.",
            }
        return {"available": True, **result}
