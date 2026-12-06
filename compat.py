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

Compatibility layer for QGIS 3 (Qt5/PyQt5) and QGIS 4 (Qt6/PyQt6).

Qt enums are written scoped everywhere (Qt.AlignmentFlag.AlignRight …);
PyQt5 accepts that as well. Only the few names that really differ
between the versions are resolved here.
"""
from qgis.core import Qgis

try:  # Qt6: QAction lives in QtGui
    from qgis.PyQt.QtGui import QAction
except ImportError:  # Qt5
    from qgis.PyQt.QtWidgets import QAction


def _qgis_enum(scope, name):
    """Qgis.<scope>.<name> (QGIS 4 / newer QGIS 3) or Qgis.<name>."""
    enum = getattr(Qgis, scope, None)
    if enum is not None and hasattr(enum, name):
        return getattr(enum, name)
    return getattr(Qgis, name)


MSG_SUCCESS = _qgis_enum('MessageLevel', 'Success')
MSG_WARNING = _qgis_enum('MessageLevel', 'Warning')


def spatial_layer_filter():
    """Layer filter for QgsMapLayerComboBox.setFilters().

    Qgis.LayerFilter exists since QGIS 3.34, before that the flags are
    defined in QgsMapLayerProxyModel.
    """
    layer_filter = getattr(Qgis, 'LayerFilter', None)
    if layer_filter is not None:
        return layer_filter.SpatialLayer
    from qgis.core import QgsMapLayerProxyModel
    return QgsMapLayerProxyModel.SpatialLayer


__all__ = ['QAction', 'MSG_SUCCESS', 'MSG_WARNING', 'spatial_layer_filter']
