# -*- coding: utf-8 -*-
"""
/***************************************************************************
 SrtmDownloader
                                 A QGIS plugin
 Downloads SRTM Tiles from NASA Server
                              -------------------
        begin                : 2017-12-30
        copyright            : (C) 2017 by Dr. Horst Duester
        email                : horst.duester@kappasys.ch
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/

Catalogue of the global DEMs offered by the OpenTopography globaldem API.
"""
import math
from dataclasses import dataclass
from typing import Optional, Tuple

EARTH_RADIUS_KM = 6371.0088


@dataclass(frozen=True)
class DemType:
    key: str
    name: str
    resolution: str
    coverage: str
    lat_range: Optional[Tuple[float, float]] = None

    @property
    def label(self):
        return f'{self.name} ({self.resolution})'

    def covers(self, south, north):
        """True if the latitude band south..north lies inside the coverage.

        Returns None if the coverage is regional and cannot be checked by a
        simple latitude band.
        """
        if self.lat_range is None:
            return None
        lat_min, lat_max = self.lat_range
        return lat_min <= south and north <= lat_max

    def overlaps(self, south, north):
        if self.lat_range is None:
            return None
        lat_min, lat_max = self.lat_range
        return south < lat_max and north > lat_min


GLOBAL = (-90.0, 90.0)

DEM_TYPES = [
    DemType('SRTMGL3', 'SRTM GL3', '90 m', '60°N – 56°S', (-56.0, 60.0)),
    DemType('SRTMGL1', 'SRTM GL1', '30 m', '60°N – 56°S', (-56.0, 60.0)),
    DemType('SRTMGL1_E', 'SRTM GL1 Ellipsoidal', '30 m', '60°N – 56°S',
            (-56.0, 60.0)),
    DemType('NASADEM', 'NASADEM', '30 m', '60°N – 56°S', (-56.0, 60.0)),
    DemType('COP30', 'Copernicus GLO-30 DSM', '30 m', 'global', GLOBAL),
    DemType('COP90', 'Copernicus GLO-90 DSM', '90 m', 'global', GLOBAL),
    DemType('AW3D30', 'ALOS World 3D', '30 m', '82°N – 82°S', (-82.0, 82.0)),
    DemType('AW3D30_E', 'ALOS World 3D Ellipsoidal', '30 m', '82°N – 82°S',
            (-82.0, 82.0)),
    DemType('EU_DTM', 'Continental Europe DTM', '30 m', 'Europe'),
    DemType('GEDI_L3', 'GEDI L3 DTM', '1000 m', '52°N – 52°S',
            (-52.0, 52.0)),
    DemType('CA_MRDEM_DSM', 'Canada MRDEM DSM', '30 m', 'Canada'),
    DemType('CA_MRDEM_DTM', 'Canada MRDEM DTM', '30 m', 'Canada'),
    DemType('SRTM15Plus', 'SRTM15+ V2.1 Bathymetry', '500 m', 'global',
            GLOBAL),
    DemType('GEBCOIceTopo', 'GEBCO Ice Surface Bathymetry', '500 m',
            'global', GLOBAL),
    DemType('GEBCOSubIceTopo', 'GEBCO Sub-Ice Bathymetry', '500 m',
            'global', GLOBAL),
]


def dem_type(key):
    """Return the DemType with the given API key, or None."""
    return next((d for d in DEM_TYPES if d.key == key), None)


def area_km2(south, north, west, east):
    """Area of a geographic bounding box on a sphere in km²."""
    if north <= south or east <= west:
        return 0.0
    lat = math.sin(math.radians(north)) - math.sin(math.radians(south))
    lon = math.radians(east - west)
    return EARTH_RADIUS_KM ** 2 * lat * lon


def _coord(value, positive, negative):
    hemi = positive if value >= 0 else negative
    return f'{abs(value):.2f}{hemi}'


def output_file_name(key, south, north, west, east):
    """File name like ``COP30_45.80N-47.81N_5.95E-10.49E.tif``."""
    return (f'{key}_{_coord(south, "N", "S")}-{_coord(north, "N", "S")}_'
            f'{_coord(west, "E", "W")}-{_coord(east, "E", "W")}.tif')
