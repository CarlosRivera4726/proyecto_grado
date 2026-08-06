FROM python:3-slim

WORKDIR /app

# Instalar dependencias del sistema necesarias para interfaces gráficas (PyQt6)
RUN apt-get update && apt-get install -y \
    xvfb \
    libglib2.0-0 \
    libgl1 \
    libegl1 \
    libxext6 \
    libdbus-1-3 \
    libxkbcommon-x11-0 \
    libxcb-cursor0 \
    libxcb-icccm4 \
    libxcb-image0 \
    libxcb-keysyms1 \
    libxcb-randr0 \
    libxcb-render-util0 \
    libxcb-shape0 \
    libxcb-xinerama0 \
    libfontconfig1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt  ./

RUN pip install --no-cache-dir -r requirements.txt

COPY . . 

CMD ["sh", "-c", "Xvfb :99 -screen 0 1024x768x24 & sleep 1 && DISPLAY=:99 python fitts_usuario.py"]
