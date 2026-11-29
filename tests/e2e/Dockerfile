# Throwaway desktop for tests/e2e/run.py: X11 (Xvfb) and wlroots Wayland (sway).
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      libwebkit2gtk-4.1-0 libayatana-appindicator3-1 libxdo3 librsvg2-common \
      xvfb openbox xdotool scrot x11-utils x11-xserver-utils xterm \
      sway grim wtype dbus dbus-x11 procps strace fonts-dejavu-core \
      python3 python3-pil python3-dbus python3-gi python3-venv \
 && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -q "fastmcp>=4.1.2"
COPY mcp-server /opt/mcp-server
RUN useradd -m tester
COPY tests/e2e /opt/e2e
USER tester
ENTRYPOINT ["python3", "/opt/e2e/run.py"]
