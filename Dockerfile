# ==============================================================================
# Dockerfile — Fitts Lab (Arquitectura MVVM, PyQt6-WebEngine & noVNC Web GUI)
# ==============================================================================
FROM python:3.12-slim

WORKDIR /app

# Configuración de variables de entorno para Python, Qt y Chromium
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    QTWEBENGINE_DISABLE_SANDBOX=1 \
    LIBGL_ALWAYS_SOFTWARE=1 \
    QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --disable-gpu --disable-dev-shm-usage" \
    DISPLAY=:99 \
    SCREEN_RESOLUTION=1920x1080x24

# 1. Instalar dependencias del sistema operativo:
#    - Xvfb, utilidades X11 y gestor de ventanas ligero (fluxbox)
#    - Servidor VNC y cliente web noVNC (para visualizar la GUI en http://localhost:6080)
#    - Soporte DBus del sistema
#    - Bibliotecas gráficas Qt6 (XCB, OpenGL software Mesa, EGL)
#    - Fuentes del sistema para renderizado tipográfico
#    - Dependencias de Chromium / QtWebEngine (NSS, ALSA, ATK, Cairo, Pango, GBM)
RUN apt-get update && apt-get install -y --no-install-recommends \
    xvfb \
    x11-utils \
    fluxbox \
    x11vnc \
    novnc \
    websockify \
    dbus \
    dbus-x11 \
    mesa-utils \
    libgl1 \
    libegl1 \
    libgl1-mesa-dri \
    libglib2.0-0 \
    libxext6 \
    libdbus-1-3 \
    libxkbcommon0 \
    libxkbcommon-x11-0 \
    libxcb1 \
    libxcb-cursor0 \
    libxcb-icccm4 \
    libxcb-image0 \
    libxcb-keysyms1 \
    libxcb-randr0 \
    libxcb-render-util0 \
    libxcb-shape0 \
    libxcb-shm0 \
    libxcb-sync1 \
    libxcb-xfixes0 \
    libxcb-xinerama0 \
    libfontconfig1 \
    libfreetype6 \
    fonts-dejavu-core \
    fonts-liberation \
    libnss3 \
    libnspr4 \
    libasound2 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libxtst6 \
    libxss1 \
    && ln -s /usr/share/novnc/vnc.html /usr/share/novnc/index.html \
    && rm -rf /var/lib/apt/lists/*

# 2. Instalar dependencias de Python
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 3. Copiar el código fuente del proyecto (respetando .dockerignore)
COPY . .

# 4. Preparar el script de entrada que gestiona Xvfb, DBus, noVNC y arranque
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && sed -i 's/\r$//' /entrypoint.sh && \
    printf '#!/bin/sh\nexit 0\n' > /usr/bin/fbsetbg && chmod +x /usr/bin/fbsetbg

# Puertos expuestos:
# - 6080: Servidor web noVNC (abrir en navegador http://localhost:6080/vnc.html)
# - 5900: Servidor VNC clásico
EXPOSE 6080 5900

# 5. Punto de inicio
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "main.py"]
