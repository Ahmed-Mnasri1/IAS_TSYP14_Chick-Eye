"""Multi-camera fusion: several cameras, one logical map of the zone (docs/multi-camera.md).

geometry.py     pixel -> floor homography, polygons
layout.py       the zone's floor map, named areas, what each camera sees (config/cameras.yaml)
association.py  one global id per bird across cameras, hidden birds in blind areas
crowding.py     where the flock gathers, aware of blind areas
fusion.py       per-camera messages in, one zone-level contract v1 message and a floor map out
"""
from .fusion import FusionEngine, load_layouts
from .layout import ZoneLayout, build_zone

__all__ = ["FusionEngine", "ZoneLayout", "build_zone", "load_layouts"]
