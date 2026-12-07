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
"""
import html
import os
import tempfile

from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
)
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QLocale, QSettings, Qt, pyqtSlot
from qgis.PyQt.QtGui import QFont, QPalette, QPixmap
from qgis.PyQt.QtWidgets import (
    QDialog,
    QFileDialog,
    QLineEdit,
)

from .about.do_about import About
from .compat import MSG_SUCCESS, MSG_WARNING
from .about.metadata import Metadata
from .dem_types import DEM_TYPES, area_km2, dem_type, output_file_name
from .downloader import Downloader
from .extent_selector import SOURCE_CANVAS, SOURCE_MANUAL, ExtentSelector

FORM_CLASS, _ = uic.loadUiType(os.path.join(
    os.path.dirname(__file__), 'srtm_downloader_dialog_base.ui'))

SETTINGS = '/SRTM-Downloader/'

# colours for the status line (readable on light and dark themes)
COLOR_ERROR = '#d64541'
COLOR_WARNING = '#e08a00'

OPENTOPOGRAPHY_SIGNUP_URL = (
    'https://portal.opentopography.org/requestService?service=api')

# Styles use palette roles, so they follow the QGIS light/dark theme.
STYLE = '''
QFrame#frm_status {
    border: 1px solid palette(mid);
    border-radius: 6px;
    background: palette(base);
}
QPushButton#btn_download, QPushButton#btn_close {
    min-height: 26px;
    padding: 4px 18px;
}
QPushButton#btn_download {
    background: palette(highlight);
    color: palette(highlighted-text);
    border: 1px solid palette(highlight);
    border-radius: 4px;
    font-weight: 600;
}
QPushButton#btn_download:hover { border-color: palette(dark); }
QPushButton#btn_download:disabled {
    background: palette(button);
    color: palette(mid);
    border-color: palette(mid);
}
QPushButton#btn_download[running="true"] {
    background: #c0392b;
    border-color: #c0392b;
    color: white;
}
QProgressBar {
    border: none;
    border-radius: 3px;
    background: palette(window);
}
QProgressBar::chunk {
    border-radius: 3px;
    background: palette(highlight);
}
'''


def format_number(value, decimals=0):
    """Number in the format of the QGIS locale (e.g. 77'865 / 77 865 / 4,2)."""
    return QLocale().toString(float(value), 'f', decimals)


class SrtmDownloaderDialogBase(QDialog, FORM_CLASS):
    """Main dialog of the SRTM-Downloader."""

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.iface = iface
        self.settings = QSettings()
        self.downloader = Downloader(self)
        self.about = None

        version = Metadata().version()
        self.setWindowTitle(f'SRTM-Downloader {version}')

        self._init_look(version)
        self._init_dem_types()
        self._init_api_key()
        self._init_extent()
        self._init_output()
        self._init_buttons()

        self.downloader.progress.connect(self._on_progress)
        self.downloader.finished.connect(self._on_finished)
        self.downloader.failed.connect(self._on_failed)
        self.downloader.canceled.connect(self._on_canceled)

        self._set_running(False)
        self.validate()
        self.resize(self.width(), self.sizeHint().height())

    # ------------------------------------------------------------------
    # setup
    # ------------------------------------------------------------------
    def _init_look(self, version):
        """Header, section titles, muted hint texts and style sheet."""
        self.setStyleSheet(STYLE)
        plugin_dir = os.path.dirname(__file__)

        icon = QPixmap(os.path.join(plugin_dir, 'icon.png'))
        if not icon.isNull():
            ratio = self.devicePixelRatioF()
            icon = icon.scaled(int(44 * ratio), int(44 * ratio),
                               Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            icon.setDevicePixelRatio(ratio)
            self.lbl_header_icon.setPixmap(icon)

        base = self.font().pointSizeF()
        if base <= 0:  # font defined in pixels
            base = 10.0
        title_font = QFont(self.font())
        title_font.setPointSizeF(base * 1.5)
        title_font.setWeight(QFont.Weight.DemiBold)
        self.lbl_title.setFont(title_font)
        self.lbl_title.setText(f'SRTM-Downloader <small>{version}</small>')

        section_font = QFont(self.font())
        section_font.setWeight(QFont.Weight.DemiBold)
        section_font.setPointSizeF(base * 1.1)
        for label in (self.lbl_sec_dataset, self.lbl_sec_extent,
                      self.lbl_sec_output):
            label.setFont(section_font)
            label.setContentsMargins(0, 8, 0, 0)

        # muted secondary texts
        color = self.palette().color(QPalette.ColorRole.WindowText)
        muted = (f'color: rgba({color.red()}, {color.green()}, '
                 f'{color.blue()}, 150);')
        small = QFont(self.font())
        small.setPointSizeF(base * 0.92)
        for label in (self.lbl_subtitle, self.lbl_dem_info,
                      self.lbl_api_link, self.lbl_file_name):
            label.setStyleSheet(muted)
            label.setFont(small)

        self.lbl_api_link.setText(
            '<a href="{0}">{1}</a>'.format(
                OPENTOPOGRAPHY_SIGNUP_URL,
                self.tr('Get a free API key from OpenTopography')))

        self.btn_about.setIcon(
            QgsApplication.getThemeIcon('/mActionHelpContents.svg'))
        self.btn_about.setText(self.tr('About'))
        self.btn_about.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        for label in (self.lbl_subtitle, self.lbl_api_link):
            label.setWordWrap(False)

    def _align_form_labels(self):
        """Give the labels of all form sections the same width."""
        labels = (self.label_8, self.label_6, self.label_5,
                  *self.extent_widget.labels)
        width = max(label.sizeHint().width() for label in labels)
        for label in labels:
            label.setMinimumWidth(width)
            label.setAlignment(Qt.AlignmentFlag.AlignRight
                               | Qt.AlignmentFlag.AlignVCenter)

    def _init_dem_types(self):
        self.cmb_demtype.clear()
        for dem in DEM_TYPES:
            self.cmb_demtype.addItem(dem.label, dem.key)

        index = self.cmb_demtype.findData(
            self.settings.value(SETTINGS + 'dem', 'COP30'))
        self.cmb_demtype.setCurrentIndex(max(index, 0))
        self.cmb_demtype.currentIndexChanged.connect(self.validate)

    def _init_api_key(self):
        self.lne_api_key.setPlaceholderText(
            self.tr('OpenTopography API key (required)'))
        self.lne_api_key.blockSignals(True)
        self.lne_api_key.setText(
            self.settings.value(SETTINGS + 'api_key', '', type=str))
        self.lne_api_key.blockSignals(False)

        self._show_key_action = self.lne_api_key.addAction(
            QgsApplication.getThemeIcon('/mActionShowAllLayers.svg'),
            QLineEdit.ActionPosition.TrailingPosition)
        self._show_key_action.setCheckable(True)
        self._show_key_action.setToolTip(self.tr('Show/hide API key'))
        self._show_key_action.toggled.connect(self._toggle_api_key)

    def _init_extent(self):
        self.extent_widget = ExtentSelector(self.iface, self)
        self.lyt_extent.addWidget(self.extent_widget)

        source = self.settings.value(
            SETTINGS + 'extent_source', SOURCE_CANVAS, type=str)
        rect = self._rect_from_string(
            self.settings.value(SETTINGS + 'extent', '', type=str))
        if rect is not None and source != SOURCE_CANVAS:
            # layer, drawn or manual: keep the last area
            self.extent_widget.setOutputExtent(rect)
            self.extent_widget.setSource(SOURCE_MANUAL)
        else:
            self.extent_widget.setSource(SOURCE_CANVAS)
            self.extent_widget.refresh()

        self.extent_widget.extentChanged.connect(self.validate)
        # hide the dialog while the user draws the extent on the canvas
        self.extent_widget.toggleDialogVisibility.connect(self.setVisible)

    def _init_output(self):
        self.lne_SRTM_path.setText(
            self.settings.value(SETTINGS + 'output_dir', '', type=str))
        self.lne_SRTM_path.textChanged.connect(self.validate)
        self.btn_file_dialog.setIcon(
            QgsApplication.getThemeIcon('/mActionFileOpen.svg'))
        self.btn_file_dialog.setToolTip(self.tr('Select output directory'))
        self.chk_load_image.setChecked(
            self.settings.value(SETTINGS + 'load_image', True, type=bool))

    def _init_buttons(self):
        self.btn_close.clicked.connect(self.close)
        self._align_form_labels()

        # wide enough for both texts, so the button does not jump
        texts = (self.tr('Download'), self.tr('Cancel'))
        metrics = self.btn_download.fontMetrics()
        width = max(metrics.horizontalAdvance(t) for t in texts)
        self.btn_download.setMinimumWidth(width + 56)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _rect_from_string(value):
        try:
            west, south, east, north = (float(v) for v in value.split(','))
        except ValueError:
            return None
        rect = QgsRectangle(west, south, east, north)
        return None if rect.isEmpty() else rect

    def _bbox(self):
        """Return (south, north, west, east) of the extent in WGS 84."""
        rect = self.extent_widget.outputExtent()
        return (rect.yMinimum(), rect.yMaximum(),
                rect.xMinimum(), rect.xMaximum())

    def _output_dir(self):
        return self.lne_SRTM_path.text().strip() or tempfile.gettempdir()

    def _output_path(self):
        south, north, west, east = self._bbox()
        name = output_file_name(
            self.cmb_demtype.currentData(), south, north, west, east)
        base, ext = os.path.splitext(os.path.join(self._output_dir(), name))
        path, counter = base + ext, 1
        while os.path.exists(path):
            path = f'{base}_{counter}{ext}'
            counter += 1
        return path

    def _set_status(self, text, color=None):
        text = html.escape(text)
        if color:
            text = f'<span style="color:{color};">{text}</span>'
        self.lbl_status.setText(text)

    def _set_running(self, running):
        for widget in (self.wdg_dataset, self.wdg_extent, self.wdg_output,
                       self.btn_close):
            widget.setEnabled(not running)

        self.btn_download.setText(
            self.tr('Cancel') if running else self.tr('Download'))
        self.btn_download.setProperty('running', running)
        self.btn_download.setEnabled(True)
        self.btn_download.style().unpolish(self.btn_download)
        self.btn_download.style().polish(self.btn_download)

        self.progress_bar.setVisible(running)
        if running:
            self.progress_bar.setRange(0, 0)
            self.progress_bar.setValue(0)

    def _save_settings(self):
        south, north, west, east = self._bbox()
        self.settings.setValue(SETTINGS + 'dem',
                               self.cmb_demtype.currentData())
        self.settings.setValue(SETTINGS + 'api_key', self.lne_api_key.text())
        self.settings.setValue(SETTINGS + 'output_dir',
                               self.lne_SRTM_path.text().strip())
        self.settings.setValue(SETTINGS + 'load_image',
                               self.chk_load_image.isChecked())
        self.settings.setValue(SETTINGS + 'extent_source',
                               self.extent_widget.source())
        self.settings.setValue(SETTINGS + 'extent',
                               f'{west},{south},{east},{north}')

    # ------------------------------------------------------------------
    # validation
    # ------------------------------------------------------------------
    def validate(self, *_args):
        """Check the input, update hints and enable the download button."""
        dem = dem_type(self.cmb_demtype.currentData())
        if dem is None or self.downloader.is_running():
            return False

        coverage = {
            'global': self.tr('global'),
            'Europe': self.tr('Europe'),
            'Canada': self.tr('Canada'),
        }.get(dem.coverage, dem.coverage)
        self.lbl_dem_info.setText(
            self.tr('Resolution: {0} · Coverage: {1}').format(
                dem.resolution, coverage))

        south, north, west, east = self._bbox()
        error = None
        warning = None

        if not self.lne_api_key.text().strip():
            error = self.tr('Please enter your OpenTopography API key.')
        elif not self.extent_widget.isValid() or north <= south \
                or east <= west:
            error = self.tr('Please define a valid area of interest.')
        elif not os.path.isdir(self._output_dir()):
            error = self.tr('The output directory does not exist.')
        elif dem.overlaps(south, north) is False:
            error = self.tr('The area you have defined is completely '
                            'outside the area covered by {0}.').format(
                                dem.name)
        elif dem.covers(south, north) is False:
            warning = self.tr('The area you have defined is partly '
                              'outside the area covered by {0}.').format(
                                  dem.name)

        self.lbl_file_name.setText(
            os.path.basename(self._output_path()) if error is None else '')

        if error:
            self._set_status(error, COLOR_ERROR)
        else:
            area = self.tr('Area: {0} km²').format(
                format_number(area_km2(south, north, west, east)))
            if warning:
                self._set_status(f'{area} – {warning}', COLOR_WARNING)
            else:
                self._set_status(area)

        self.btn_download.setEnabled(error is None)
        return error is None

    # ------------------------------------------------------------------
    # download
    # ------------------------------------------------------------------
    @pyqtSlot()
    def on_btn_download_clicked(self):
        if self.downloader.is_running():
            self.downloader.cancel()
            return
        if not self.validate():
            return
        self._save_settings()

        south, north, west, east = self._bbox()
        self._set_running(True)
        self._set_status(self.tr('Waiting for OpenTopography …'))
        self.downloader.start(
            self.cmb_demtype.currentData(), south, north, west, east,
            self.lne_api_key.text().strip(), self._output_path())

    def _on_progress(self, received, total):
        megabytes = received / 1048576
        if total > 0:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(int(received * 100 / total))
            self._set_status(self.tr('Downloading … {0} of {1} MB').format(
                format_number(megabytes, 1),
                format_number(total / 1048576, 1)))
        elif received > 0:
            self._set_status(
                self.tr('Downloading … {0} MB').format(
                    format_number(megabytes, 1)))

    def _on_finished(self, path):
        self._set_running(False)
        self.validate()
        self._set_status(self.tr('Saved: {0}').format(path))

        if self.chk_load_image.isChecked():
            name = os.path.splitext(os.path.basename(path))[0]
            layer = QgsRasterLayer(path, name)
            if layer.isValid():
                QgsProject.instance().addMapLayer(layer)
            else:
                self.iface.messageBar().pushMessage(
                    'SRTM-Downloader',
                    self.tr('The downloaded file could not be loaded: {0}')
                    .format(path),
                    MSG_WARNING)
                return

        self.iface.messageBar().pushMessage(
            'SRTM-Downloader',
            self.tr('DEM downloaded: {0}').format(path),
            MSG_SUCCESS, 5)

    def _on_failed(self, message):
        self._set_running(False)
        self.validate()
        self._set_status(self.tr('Download failed: {0}').format(message),
                         COLOR_ERROR)

    def _on_canceled(self):
        self._set_running(False)
        self.validate()
        self._set_status(self.tr('Download canceled.'), COLOR_WARNING)

    # ------------------------------------------------------------------
    # slots
    # ------------------------------------------------------------------
    def _toggle_api_key(self, visible):
        self.lne_api_key.setEchoMode(
            QLineEdit.EchoMode.Normal if visible
            else QLineEdit.EchoMode.Password)
        self._show_key_action.setIcon(QgsApplication.getThemeIcon(
            '/mActionHideAllLayers.svg' if visible
            else '/mActionShowAllLayers.svg'))

    @pyqtSlot(str)
    def on_lne_api_key_textChanged(self, text):
        self.settings.setValue(SETTINGS + 'api_key', text)
        self.validate()

    @pyqtSlot()
    def on_btn_file_dialog_clicked(self):
        start = self.lne_SRTM_path.text().strip() or os.path.expanduser('~')
        directory = QFileDialog.getExistingDirectory(
            self, self.tr('Open Directory'), start,
            QFileDialog.Option.ShowDirsOnly
            | QFileDialog.Option.DontResolveSymlinks)
        if directory:
            self.lne_SRTM_path.setText(directory)

    @pyqtSlot()
    def on_btn_about_clicked(self):
        if self.about is None:
            self.about = About(self)
        self.about.exec()

    def showEvent(self, event):
        """Follow the map canvas / layer if that is the selected source."""
        self.extent_widget.refresh()
        super().showEvent(event)

    def reject(self):
        """Esc / close: cancel a running download, then close."""
        if self.downloader.is_running():
            self.downloader.cancel()
            return
        self.extent_widget.cancelDrawing()
        self._save_settings()
        super().reject()
