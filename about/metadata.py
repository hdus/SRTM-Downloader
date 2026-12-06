# -*- coding: utf-8 -*-
"""
/***************************************************************************
                             -------------------
begin                : 2016-12-02
copyright            : (C) 2016 by Dr. Horst Duester
email                : horst.duester@kappasys.ch
 ***************************************************************************/

Read-only access to the plugin's metadata.txt.
"""
import os
from configparser import ConfigParser


class Metadata:
    """Values of the [general] section of metadata.txt.

    ConfigParser stores keys in lower case, so all lookups are done case
    insensitively. Missing keys return an empty string.
    """

    def __init__(self):
        self.result = {}
        self._read_metadata()

    def _read_metadata(self):
        path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), 'metadata.txt')
        config = ConfigParser(interpolation=None)
        with open(path, encoding='utf-8') as f:
            config.read_file(f)
        if config.has_section('general'):
            self.result = dict(config.items('general'))

    def get(self, key, default=''):
        return self.result.get(key.lower(), default)

    def version(self):
        return self.get('version')

    def description(self):
        return self.get('description')

    def about(self):
        return self.get('about')

    def name(self):
        return self.get('name')

    def qgisMinimumVersion(self):
        return self.get('qgisMinimumVersion')

    def qgisMaximumVersion(self):
        return self.get('qgisMaximumVersion')

    def author(self):
        return self.get('author')

    def email(self):
        return self.get('email')

    def homepage(self):
        return self.get('homepage')

    def tracker(self):
        return self.get('tracker')

    def repository(self):
        return self.get('repository')

    def changelog(self):
        return self.get('changelog')
