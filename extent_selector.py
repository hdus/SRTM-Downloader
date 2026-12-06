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

Compact selector for the area of interest in WGS 84.

A combo box chooses the source (map canvas, layer extent, drawn on the map
or entered manually); four spin boxes show and edit the bounding box.
"""
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsProject,
    QgsRectangle,
)
from qgis.gui import QgsMapLayerComboBox, QgsMapToolExtent
from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QWidget,
)

from .compat import spatial_layer_filter

WGS84 = 'EPSG:4326'

SOURCE_CANVAS = 'canvas'
SOURCE_LAYER = 'layer'
SOURCE_DRAW = 'draw'
SOURCE_MANUAL = 'manual'


class ExtentSelector(QWidget):
    """Area of interest selector.

    Signals:
        extentChanged(): the bounding box has changed
        toggleDialogVisibility(bool): hide/show the dialog while drawing
    """

    extentChanged = pyqtSignal()
    toggleDialogVisibility = pyqtSignal(bool)

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.canvas = iface.mapCanvas()
        self._updating = False
        self._map_tool = None
        self._previous_tool = None
        self._build_ui()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _build_ui(self):
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        # source row: combo + layer combo
        self.cmb_source = QComboBox(self)
        self.cmb_source.addItem(self.tr('Map canvas extent'), SOURCE_CANVAS)
        self.cmb_source.addItem(self.tr('Layer extent'), SOURCE_LAYER)
        self.cmb_source.addItem(self.tr('Draw on map'), SOURCE_DRAW)
        self.cmb_source.addItem(self.tr('Manual input'), SOURCE_MANUAL)
        self.cmb_source.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToContents)

        self.cmb_layer = QgsMapLayerComboBox(self)
        self.cmb_layer.setFilters(spatial_layer_filter())
        self.cmb_layer.setSizePolicy(QSizePolicy.Policy.Expanding,
                                     QSizePolicy.Policy.Fixed)

        source_row = QHBoxLayout()
        source_row.addWidget(self.cmb_source)
        source_row.addWidget(self.cmb_layer, 1)
        self.label_source = QLabel(self.tr('Source:'), self)
        form.addRow(self.label_source, source_row)

        # coordinates: two columns (north/south, west/east)
        self.spb_north = self._spin_box(-90, 90)
        self.spb_south = self._spin_box(-90, 90)
        self.spb_west = self._spin_box(-180, 180)
        self.spb_east = self._spin_box(-180, 180)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        for row, col, text, spin in (
                (0, 0, self.tr('North'), self.spb_north),
                (0, 2, self.tr('South'), self.spb_south),
                (1, 0, self.tr('West'), self.spb_west),
                (1, 2, self.tr('East'), self.spb_east)):
            grid.addWidget(QLabel(text, self), row, col)
            grid.addWidget(spin, row, col + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        self.label_coordinates = QLabel(self.tr('Coordinates:'), self)
        form.addRow(self.label_coordinates, grid)

        self.cmb_source.activated.connect(self._on_source_activated)
        self.cmb_layer.layerChanged.connect(self._on_layer_changed)
        for spin in (self.spb_north, self.spb_south,
                     self.spb_west, self.spb_east):
            spin.valueChanged.connect(self._on_manual_edit)

        self._update_layer_visibility()

    def _spin_box(self, minimum, maximum):
        spin = QDoubleSpinBox(self)
        spin.setRange(minimum, maximum)
        spin.setDecimals(4)
        spin.setSingleStep(0.1)
        spin.setSuffix(' °')
        spin.setKeyboardTracking(False)
        return spin

    @property
    def labels(self):
        """Form labels, so the dialog can align them with other sections."""
        return (self.label_source, self.label_coordinates)

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def source(self):
        return self.cmb_source.currentData()

    def setSource(self, source):
        index = self.cmb_source.findData(source)
        if index >= 0:
            self.cmb_source.setCurrentIndex(index)
        self._update_layer_visibility()

    def outputExtent(self):
        """Bounding box in WGS 84 as QgsRectangle."""
        return QgsRectangle(self.spb_west.value(), self.spb_south.value(),
                            self.spb_east.value(), self.spb_north.value())

    def setOutputExtent(self, rect):
        """Set the WGS 84 bounding box without changing the source."""
        self._updating = True
        try:
            self.spb_west.setValue(rect.xMinimum())
            self.spb_east.setValue(rect.xMaximum())
            self.spb_south.setValue(rect.yMinimum())
            self.spb_north.setValue(rect.yMaximum())
        finally:
            self._updating = False
        self.extentChanged.emit()

    def isValid(self):
        return (self.spb_north.value() > self.spb_south.value()
                and self.spb_east.value() > self.spb_west.value())

    def refresh(self):
        """Re-apply the current source (e.g. when the dialog is shown)."""
        source = self.source()
        if source == SOURCE_CANVAS:
            self._apply_canvas_extent()
        elif source == SOURCE_LAYER:
            self._apply_layer_extent()

    def cancelDrawing(self):
        self._restore_map_tool()

    # ------------------------------------------------------------------
    # sources
    # ------------------------------------------------------------------
    def _on_source_activated(self, _index):
        self._update_layer_visibility()
        source = self.source()
        if source == SOURCE_CANVAS:
            self._apply_canvas_extent()
        elif source == SOURCE_LAYER:
            self._apply_layer_extent()
        elif source == SOURCE_DRAW:
            self._start_drawing()

    def _update_layer_visibility(self):
        self.cmb_layer.setVisible(self.source() == SOURCE_LAYER)

    def _on_layer_changed(self, _layer):
        if self.source() == SOURCE_LAYER:
            self._apply_layer_extent()

    def _on_manual_edit(self, _value):
        if self._updating:
            return
        self.setSource(SOURCE_MANUAL)
        self.extentChanged.emit()

    def _apply_rect(self, rect, crs):
        if rect is None or rect.isEmpty():
            return
        wgs84 = QgsCoordinateReferenceSystem(WGS84)
        if crs is not None and crs.isValid() and crs != wgs84:
            transform = QgsCoordinateTransform(
                crs, wgs84, QgsProject.instance())
            try:
                rect = transform.transformBoundingBox(rect)
            except QgsCsException:
                return
        rect = QgsRectangle(
            max(rect.xMinimum(), -180.0), max(rect.yMinimum(), -90.0),
            min(rect.xMaximum(), 180.0), min(rect.yMaximum(), 90.0))
        self.setOutputExtent(rect)

    def _apply_canvas_extent(self):
        self._apply_rect(self.canvas.extent(),
                         self.canvas.mapSettings().destinationCrs())

    def _apply_layer_extent(self):
        layer = self.cmb_layer.currentLayer()
        if layer is not None:
            self._apply_rect(layer.extent(), layer.crs())

    # ------------------------------------------------------------------
    # drawing on the map
    # ------------------------------------------------------------------
    def _start_drawing(self):
        if self._map_tool is None:
            self._map_tool = QgsMapToolExtent(self.canvas)
            self._map_tool.extentChanged.connect(self._on_drawn)
            self._map_tool.deactivated.connect(self._on_tool_deactivated)
        self._previous_tool = self.canvas.mapTool()
        self.canvas.setMapTool(self._map_tool)
        self.toggleDialogVisibility.emit(False)

    def _on_drawn(self, rect):
        if rect.isEmpty():
            return
        self._apply_rect(rect, self.canvas.mapSettings().destinationCrs())
        self._restore_map_tool()

    def _on_tool_deactivated(self):
        # user switched to another map tool: bring the dialog back
        self.toggleDialogVisibility.emit(True)

    def _restore_map_tool(self):
        if self._map_tool is None:
            return
        self._map_tool.clearRubberBand()
        if self.canvas.mapTool() is self._map_tool:
            if self._previous_tool is not None:
                self.canvas.setMapTool(self._previous_tool)
            else:
                self.canvas.unsetMapTool(self._map_tool)
        self._previous_tool = None
        self.toggleDialogVisibility.emit(True)
