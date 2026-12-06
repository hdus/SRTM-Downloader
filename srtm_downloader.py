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
import os

from qgis.PyQt.QtCore import QCoreApplication, QSettings, QTranslator
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .srtm_downloader_dialog_base import SrtmDownloaderDialogBase

MENU = 'SRTM-Downloader'


class SrtmDownloader:
    """QGIS plugin implementation."""

    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action = None
        self.dlg = None
        self.translator = None
        self._install_translator()

    def _install_translator(self):
        locale = QSettings().value('locale/userLocale', '', type=str)
        for code in (locale, locale[:2]):
            path = os.path.join(self.plugin_dir, 'i18n',
                                f'srtmdownload_{code}.qm')
            if code and os.path.exists(path):
                self.translator = QTranslator()
                if self.translator.load(path):
                    QCoreApplication.installTranslator(self.translator)
                else:
                    self.translator = None
                break

    @staticmethod
    def tr(message):
        return QCoreApplication.translate('SrtmDownloader', message)

    def initGui(self):
        """Create the menu entry and toolbar icon inside the QGIS GUI."""
        self.action = QAction(
            QIcon(os.path.join(self.plugin_dir, 'icon.png')),
            self.tr('SRTM Downloader'),
            self.iface.mainWindow())
        self.action.setObjectName('SrtmDownloaderAction')
        self.action.setStatusTip(
            self.tr('Download global DEMs from OpenTopography'))
        self.action.triggered.connect(self.run)

        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu(MENU, self.action)

    def unload(self):
        """Remove the plugin menu item, icon, dialog and translator."""
        if self.dlg is not None:
            self.dlg.downloader.cancel()
            self.dlg.extent_widget.cancelDrawing()
            self.dlg.close()
            self.dlg.deleteLater()
            self.dlg = None

        if self.action is not None:
            self.iface.removePluginMenu(MENU, self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action.deleteLater()
            self.action = None

        if self.translator is not None:
            QCoreApplication.removeTranslator(self.translator)
            self.translator = None

    def run(self):
        """Show the (single) dialog instance."""
        if self.dlg is None:
            self.dlg = SrtmDownloaderDialogBase(
                self.iface, self.iface.mainWindow())
        self.dlg.show()
        self.dlg.raise_()
        self.dlg.activateWindow()
