FROM ghcr.io/home-assistant/base-python:3.14-alpine3.24

ARG BUILD_VERSION=1.1.0
ARG BUILD_ARCH

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}" \
  org.opencontainers.image.title="Reolink UID" \
  org.opencontainers.image.description="Home Assistant add-on to add Reolink cameras by UID or QR code" \
  org.opencontainers.image.source="https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant" \
  org.opencontainers.image.licenses="MIT"

ENV \
  PYTHONUNBUFFERED=1 \
  PYTHONDONTWRITEBYTECODE=1 \
  REOLINK_UUID_DATA=/data \
  REOLINK_UUID_SHARE=/share/reolink_uuid

RUN \
  apk add --no-cache \
    zbar \
    libjpeg-turbo \
    libstdc++ \
  && pip3 install --no-cache-dir --upgrade pip

COPY app/requirements.txt /opt/reolink_uuid/requirements.txt
RUN pip3 install --no-cache-dir -r /opt/reolink_uuid/requirements.txt

COPY app /opt/reolink_uuid
COPY custom_components /opt/reolink_uuid/custom_components
COPY rootfs /

RUN chmod a+x /etc/s6-overlay/s6-rc.d/reolink-uuid/run \
  && chmod a+x /etc/s6-overlay/s6-rc.d/reolink-uuid/finish
