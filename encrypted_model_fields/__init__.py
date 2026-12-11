from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("django-encrypted-model-fields")
except PackageNotFoundError:  # pragma: no cover - source checkout that is not installed
    __version__ = "0.0.0"
