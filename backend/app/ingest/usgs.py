"""USGS-compatible entrypoint — delegates to merged USGS+EMSC ingest."""

from .quakes import refresh_earthquakes

__all__ = ["refresh_earthquakes"]
