class BackendDataError(Exception):
    """Base error for missing or unusable project data/artifacts."""


class ResourceUnavailableError(BackendDataError):
    """A required local file is not available yet."""


class InvalidDataError(BackendDataError):
    """A local file exists but does not match the expected format."""


class ForecastWindowError(BackendDataError):
    """There is no usable continuous history window for forecasting."""
