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

Asynchronous download of global DEMs from the OpenTopography API.

The download runs through QgsNetworkAccessManager, so the QGIS proxy,
SSL and authentication settings are respected and the GUI stays
responsive. No third-party packages (requests, defusedxml) are needed.
"""
import html
import os
import re

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QObject, QUrl, QUrlQuery, pyqtSignal
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

API_URL = 'https://portal.opentopography.org/API/globaldem'

_TAG_RE = re.compile(r'<[^>]+>')


def extract_error_message(body, fallback):
    """Extract a readable message from an OpenTopography error response.

    The API answers errors either as plain text or as a small XML/HTML
    document like ``<error>Error: Invalid API Key</error>``. The body is
    never parsed as XML: tags are stripped with a regular expression, so
    there is no XML attack surface.
    """
    text = html.unescape(_TAG_RE.sub(' ', body or '')).strip()
    text = ' '.join(text.split())
    if text.lower().startswith('error:'):
        text = text[len('error:'):].strip()
    return text[:500] or fallback


class Downloader(QObject):
    """Downloads one DEM extract to a file.

    Signals:
        progress(received, total): bytes received; total is -1 if unknown
        finished(path): download completed successfully
        failed(message): download failed (HTTP, network or file error)
        canceled(): download was canceled by the user
    """

    progress = pyqtSignal(int, int)
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)
    canceled = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._reply = None
        self._file = None
        self._out_path = None
        self._part_path = None
        self._error_body = b''
        self._http_ok = None
        self._canceled = False
        self._write_error = None

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    @staticmethod
    def build_url(product, south, north, west, east, api_key):
        url = QUrl(API_URL)
        query = QUrlQuery()
        query.addQueryItem('demtype', product)
        query.addQueryItem('south', f'{south:.6f}')
        query.addQueryItem('north', f'{north:.6f}')
        query.addQueryItem('west', f'{west:.6f}')
        query.addQueryItem('east', f'{east:.6f}')
        query.addQueryItem('outputFormat', 'GTiff')
        query.addQueryItem('API_Key', api_key)
        url.setQuery(query)
        return url

    def is_running(self):
        return self._reply is not None

    def start(self, product, south, north, west, east, api_key, out_path):
        """Start the download. Results are reported via signals."""
        if self.is_running():
            return

        self._out_path = out_path
        self._part_path = out_path + '.part'
        self._error_body = b''
        self._http_ok = None
        self._canceled = False
        self._write_error = None

        try:
            self._file = open(self._part_path, 'wb')
        except OSError as e:
            self.failed.emit(str(e))
            return

        request = QNetworkRequest(
            self.build_url(product, south, north, west, east, api_key))
        self._reply = QgsNetworkAccessManager.instance().get(request)
        self._reply.metaDataChanged.connect(self._on_meta_data)
        self._reply.readyRead.connect(self._on_ready_read)
        self._reply.downloadProgress.connect(self._on_progress)
        self._reply.finished.connect(self._on_finished)

    def cancel(self):
        if self._reply is not None:
            self._canceled = True
            self._reply.abort()

    # ------------------------------------------------------------------
    # reply handling
    # ------------------------------------------------------------------
    def _status_code(self):
        return self._reply.attribute(
            QNetworkRequest.Attribute.HttpStatusCodeAttribute)

    def _on_meta_data(self):
        status = self._status_code()
        if status is not None:
            self._http_ok = 200 <= int(status) < 300

    def _on_ready_read(self):
        data = bytes(self._reply.readAll())
        if self._http_ok is False:
            # keep the (small) error body for the message, never write it
            self._error_body += data[:65536]
            return
        try:
            self._file.write(data)
        except OSError as e:
            self._write_error = str(e)
            self.cancel()

    def _on_progress(self, received, total):
        if self._http_ok is not False:
            self.progress.emit(int(received), int(total))

    def _on_finished(self):
        reply = self._reply
        if reply.bytesAvailable():
            self._on_ready_read()

        self._file.close()
        self._file = None
        error = reply.error()
        status = self._status_code()
        reply.deleteLater()
        self._reply = None

        if self._canceled:
            self._remove_part()
            if self._write_error:
                self.failed.emit(self._write_error)
            else:
                self.canceled.emit()
            return

        if self._http_ok is False or (
                status is not None and not 200 <= int(status) < 300):
            self._remove_part()
            body = self._error_body.decode('utf-8', 'replace')
            self.failed.emit(extract_error_message(
                body, f'HTTP {status}: {reply.errorString()}'))
            return

        if error != QNetworkReply.NetworkError.NoError:
            self._remove_part()
            self.failed.emit(reply.errorString())
            return

        try:
            os.replace(self._part_path, self._out_path)
        except OSError as e:
            self._remove_part()
            self.failed.emit(str(e))
            return

        self.finished.emit(self._out_path)

    def _remove_part(self):
        try:
            if self._part_path and os.path.exists(self._part_path):
                os.remove(self._part_path)
        except OSError:
            pass
