#!/bin/bash
set -e

# 1. Iniciar DBus para evitar advertencias de Chromium / QtWebEngine
mkdir -p /var/run/dbus
if [ ! -f /etc/machine-id ] && [ ! -f /var/lib/dbus/machine-id ]; then
    dbus-uuidgen --ensure 2>/dev/null || true
fi
if [ -x /etc/init.d/dbus ]; then
    /etc/init.d/dbus start > /dev/null 2>&1 || true
fi

# 2. Configuración del servidor virtual X11 (Xvfb)
if [ -z "$DISPLAY" ] || [ "$DISPLAY" = ":99" ]; then
    export DISPLAY=:99
    
    # Limpiar bloqueos residuales de X11 en contenedores reutilizados
    rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true
    
    RES="${SCREEN_RESOLUTION:-1920x1080x24}"
    echo "[Entrypoint] Iniciando servidor virtual Xvfb en ${DISPLAY} (${RES})..."
    Xvfb :99 -screen 0 "${RES}" -ac +extension GLX +render -noreset > /dev/null 2>&1 &
    sleep 1

    # Configurar fondo neutro y desactivar advertencia de fbsetbg en fluxbox
    mkdir -p /root/.fluxbox
    echo 'session.screen0.rootCommand: xsetroot -solid "#1e1e2e"' > /root/.fluxbox/init
    # Reemplazar fbsetbg con un script silencioso para evitar el popup de advertencia
    printf '#!/bin/sh\nexit 0\n' > /usr/bin/fbsetbg
    chmod +x /usr/bin/fbsetbg


    # Iniciar gestor de ventanas ligero para controlar ventanas maximizadas
    if command -v fluxbox >/dev/null 2>&1; then
        fluxbox > /dev/null 2>&1 &
    fi
    xsetroot -solid "#1e1e2e" 2>/dev/null || true


    # Iniciar servidor VNC y puente noVNC (acceso visual web desde el navegador)
    if command -v x11vnc >/dev/null 2>&1; then
        x11vnc -display :99 -forever -shared -nopw -quiet -bg > /dev/null 2>&1
    fi
    if command -v websockify >/dev/null 2>&1 && [ -d /usr/share/novnc ]; then
        websockify --web /usr/share/novnc 6080 localhost:5900 > /dev/null 2>&1 &
        echo "[Entrypoint] 🌐 Interfaz gráfica accesible en tu navegador: http://localhost:6080/"
    fi
else
    echo "[Entrypoint] Usando servidor X externo en DISPLAY=${DISPLAY}"
fi

if [ -z "$MONGO_PASSWORD" ] || [ -z "$MONGO_USER" ]; then
    echo "[Entrypoint] ℹ️  Aviso: MongoDB no configurado. Para conectar con la base de datos Atlas, ejecuta: docker run -p 6080:6080 --env-file .env fitts-lab"
fi

# 3. Si se suministran argumentos, ejecutar el comando especificado;
# de lo contrario, arrancar el punto de entrada principal (main.py)
if [ $# -gt 0 ]; then
    echo "[Entrypoint] Ejecutando comando: $@"
    exec "$@"
else
    echo "[Entrypoint] Iniciando Fitts Lab (python main.py)..."
    exec python main.py
fi
