# SRTM-Downloader

QGIS plugin that downloads global elevation models from the
[OpenTopography Global DEM API](https://portal.opentopography.org/apidocs/)
and loads them into QGIS.

Requires QGIS 3.22 or newer; runs on QGIS 3 (Qt5) and QGIS 4 (Qt6).

Supported datasets: SRTM GL1/GL3 (incl. ellipsoidal), NASADEM,
Copernicus GLO-30/GLO-90, ALOS World 3D, Continental Europe DTM, GEDI L3,
Canada MRDEM DSM/DTM, SRTM15+ and GEBCO.

## Usage

1. Request a free API key at
   <https://portal.opentopography.org/requestService?service=api>.
2. Open *Plugins → SRTM-Downloader*, choose the dataset and enter the key.
3. Define the area of interest: map canvas extent, layer extent or draw it
   on the map.
4. Choose an output directory (empty = system temp directory) and click
   *Download*.

The download runs in the background through the QGIS network manager
(proxy settings are respected) and can be aborted at any time.

## Development

    git clone --recurse-submodules https://github.com/hdus/SRTM-Downloader
    git submodule update --remote about

Update translations:

    pylupdate6 *.py about/*.py *.ui about/*.ui -ts i18n/template.ts
    lrelease i18n/*.ts
