# -*- coding: utf-8 -*-
"""
/***************************************************************************
                                 A QGIS plugin
 Class for managing Plugin Abouts
                              -------------------
        begin                : 2014-01-15
        copyright            : (C) 2014 by Dr. Horst Duester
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

from qgis.PyQt import uic
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import QDialog

from .metadata import Metadata

FORM_CLASS, _ = uic.loadUiType(os.path.join(
    os.path.dirname(__file__), 'ui_about.ui'))


def _link(url):
    url = html.escape(url)
    return f'<a href="{url}">{url}</a>' if url else ''


class About(QDialog, FORM_CLASS):
    """About dialog filled from metadata.txt."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.metadata = Metadata()
        md = self.metadata

        self.setWindowTitle(
            self.tr('About {0} {1}').format(md.name(), md.version()))
        self.lblName.setText(html.escape(md.name()))
        self.lblVersion.setText(
            self.tr('Version: {0}').format(md.version()))

        icon = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            'icon.png')
        if os.path.exists(icon):
            self.lblIcon.setPixmap(QPixmap(icon).scaled(
                64, 64, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))

        self.tabWidget.setTabText(0, md.name())
        self.tabWidget.setTabText(1, self.tr('Author'))
        self.tabWidget.setTabText(2, self.tr('Contact'))
        self.tabWidget.setTabText(3, self.tr('Change Log'))

        description = html.escape(md.description())
        about = html.escape(md.about())
        self.memAbout.setHtml(
            f'<h3>{description}</h3><p>{about}</p>')

        self.memContrib.setHtml(
            '<p><b>{0}</b></p><p>{1}</p>'.format(
                self.tr('Author(s):'), html.escape(md.author())))

        email = html.escape(md.email())
        resources = '<br>'.join(
            filter(None, (_link(md.homepage()), _link(md.tracker()),
                          _link(md.repository()))))
        contact = self.tr('Contact:')
        plugin_resources = self.tr('Plugin Resources:')
        self.memAcknowl.setHtml(
            f'<p><b>{contact}</b><br>'
            f'{html.escape(md.author())}<br>'
            f'<a href="mailto:{email}">{email}</a></p>'
            f'<p><b>{plugin_resources}</b><br>{resources}</p>')

        self.memChangeLog.setPlainText(md.changelog().strip())
