"""
model/fitts_web_scripts.py — Scripts JavaScript inyectables para QWebEngineView
=============================================================================
Provee la lógica del lado del cliente web para:
1. TESTER: Inspeccionar elementos del DOM, visualizarlos, extraer selectores CSS
   únicos, coordenadas reales (boundingClientRect) y definir punto de inicio.
2. USUARIO: Inyectar marcadores de tareas objetivo de manera 100% invisible,
   monitorear su posición en pantalla y detectar clics de interacción para
   medir tiempos de movimiento (Ley de Fitts).
"""

# Script para qwebchannel (versión embebida para garantizar disponibilidad total)
QWEBCHANNEL_JS = r"""
"use strict";
var QWebChannel = function(transport, initCallback) {
    if (typeof transport !== "object" || typeof transport.send !== "function") {
        console.error("The QWebChannel transport object is invalid.");
        return;
    }
    var channel = this;
    this.transport = transport;
    this.registeredObjects = {};
    this.objects = {};
    this.send = function(data) {
        channel.transport.send(JSON.stringify(data));
    };
    this.transport.onmessage = function(message) {
        var data = message.data;
        if (typeof data === "string") {
            data = JSON.parse(data);
        }
        switch (data.type) {
            case 1:
                channel.handleSignal(data);
                break;
            case 2:
                channel.handleResponse(data);
                break;
            case 3:
                channel.handlePropertyUpdate(data);
                break;
            default:
                console.error("invalid message received:", message.data);
                break;
        }
    };
    this.execCallbacks = {};
    this.execId = 0;
    this.exec = function(data, callback) {
        data.id = channel.execId++;
        if (callback) channel.execCallbacks[data.id] = callback;
        channel.send(data);
    };
    this.handleSignal = function(message) {
        var object = channel.objects[message.object];
        if (object) {
            object.signalEmitted(message.signal, message.args);
        }
    };
    this.handleResponse = function(message) {
        if (!message.id) return;
        var callback = channel.execCallbacks[message.id];
        delete channel.execCallbacks[message.id];
        if (callback) callback(message.response);
    };
    this.handlePropertyUpdate = function(message) {
        for (var i in message.data) {
            var data = message.data[i];
            var object = channel.objects[data.object];
            if (object) {
                object.propertyUpdate(data.signals, data.properties);
            }
        }
    };
    this.send({type: 0});
};
"""

# SCRIPT TESTER: Inspector de DOM y Selector de Objetivos
JS_TESTER_INSPECTOR = r"""
(function() {
    if (window.__fittsTesterInstalled) {
        return;
    }
    window.__fittsTesterInstalled = true;
    window.__fittsMode = 'none'; // 'inspect_target' | 'pick_start' | 'none'

    // Estilos para el resaltado del elemento bajo el cursor
    var highlightBox = document.createElement('div');
    highlightBox.id = '__fitts_highlight_box';
    highlightBox.style.position = 'absolute';
    highlightBox.style.pointerEvents = 'none';
    highlightBox.style.border = '2px solid #0A66C2';
    highlightBox.style.backgroundColor = 'rgba(10, 102, 194, 0.15)';
    highlightBox.style.zIndex = '2147483646';
    highlightBox.style.display = 'none';
    highlightBox.style.transition = 'all 0.05s ease';
    highlightBox.style.boxSizing = 'border-box';
    document.body.appendChild(highlightBox);

    // Etiqueta flotante con info del tag
    var tagBadge = document.createElement('div');
    tagBadge.id = '__fitts_tag_badge';
    tagBadge.style.position = 'absolute';
    tagBadge.style.pointerEvents = 'none';
    tagBadge.style.backgroundColor = '#0A66C2';
    tagBadge.style.color = '#FFFFFF';
    tagBadge.style.fontFamily = 'monospace';
    tagBadge.style.fontSize = '11px';
    tagBadge.style.padding = '2px 6px';
    tagBadge.style.borderRadius = '3px';
    tagBadge.style.zIndex = '2147483647';
    tagBadge.style.display = 'none';
    tagBadge.style.whiteSpace = 'nowrap';
    document.body.appendChild(tagBadge);

    // Indicador visual de punto de inicio seleccionado
    var startDot = document.createElement('div');
    startDot.id = '__fitts_start_dot';
    startDot.style.position = 'absolute';
    startDot.style.pointerEvents = 'none';
    startDot.style.width = '16px';
    startDot.style.height = '16px';
    startDot.style.borderRadius = '50%';
    startDot.style.backgroundColor = '#0A66C2';
    startDot.style.border = '2px solid #FFFFFF';
    startDot.style.boxShadow = '0 0 8px rgba(0,0,0,0.4)';
    startDot.style.zIndex = '2147483647';
    startDot.style.display = 'none';
    startDot.style.transform = 'translate(-50%, -50%)';
    document.body.appendChild(startDot);

    // Generador de selector CSS único y robusto
    function getCssSelector(el) {
        if (!(el instanceof Element)) return '';
        if (el.id) {
            return '#' + CSS.escape(el.id);
        }
        var path = [];
        while (el && el.nodeType === Node.ELEMENT_NODE) {
            var selector = el.nodeName.toLowerCase();
            if (el.id) {
                selector += '#' + CSS.escape(el.id);
                path.unshift(selector);
                break;
            } else {
                var sibling = el;
                var nth = 1;
                while (sibling = sibling.previousElementSibling) {
                    if (sibling.nodeName.toLowerCase() === selector) nth++;
                }
                if (nth !== 1) selector += ":nth-of-type(" + nth + ")";
            }
            path.unshift(selector);
            el = el.parentNode;
            if (!el || el === document.body || el === document.documentElement) break;
        }
        return path.join(' > ');
    }

    // Manejador de movimiento del mouse sobre la página (hover)
    document.addEventListener('mouseover', function(e) {
        if (window.__fittsMode !== 'inspect_target') return;
        var el = e.target;
        if (!el || el === highlightBox || el === tagBadge || el === startDot) return;

        var rect = el.getBoundingClientRect();
        var scrollX = window.scrollX || window.pageXOffset;
        var scrollY = window.scrollY || window.pageYOffset;

        highlightBox.style.left = (rect.left + scrollX) + 'px';
        highlightBox.style.top = (rect.top + scrollY) + 'px';
        highlightBox.style.width = rect.width + 'px';
        highlightBox.style.height = rect.height + 'px';
        highlightBox.style.display = 'block';

        var tagText = el.tagName.toLowerCase();
        if (el.id) tagText += '#' + el.id;
        else if (el.className && typeof el.className === 'string') {
            var cls = el.className.trim().split(/\s+/)[0];
            if (cls) tagText += '.' + cls;
        }
        tagText += ' (' + Math.round(rect.width) + 'x' + Math.round(rect.height) + ')';
        tagBadge.innerText = tagText;
        tagBadge.style.left = (rect.left + scrollX) + 'px';
        tagBadge.style.top = Math.max(0, (rect.top + scrollY - 22)) + 'px';
        tagBadge.style.display = 'block';
    }, true);

    // Manejador de clics en la página
    document.addEventListener('click', function(e) {
        if (window.__fittsMode === 'none') return;

        if (window.__fittsMode === 'inspect_target') {
            e.preventDefault();
            e.stopPropagation();

            var el = e.target;
            if (!el || el === highlightBox || el === tagBadge || el === startDot) return;

            var rect = el.getBoundingClientRect();
            var selector = getCssSelector(el);
            var innerText = (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || '').trim();
            if (innerText.length > 50) innerText = innerText.substring(0, 47) + '...';

            var payload = {
                tag: el.tagName,
                id: el.id || '',
                classes: typeof el.className === 'string' ? el.className : '',
                selector: selector,
                text: innerText,
                x: Math.round(rect.left),
                y: Math.round(rect.top),
                width: Math.max(1, Math.round(rect.width)),
                height: Math.max(1, Math.round(rect.height)),
                page_x: Math.round(rect.left + (window.scrollX || window.pageXOffset)),
                page_y: Math.round(rect.top + (window.scrollY || window.pageYOffset)),
                html_snippet: el.outerHTML ? el.outerHTML.substring(0, 200) : ''
            };

            // Inyectar atributo marcador visible solo en el DOM
            el.setAttribute('data-fitts-target', 'true');

            // Notificar a Python via puente o retorno
            if (window.fittsBridge && window.fittsBridge.onElementSelected) {
                window.fittsBridge.onElementSelected(JSON.stringify(payload));
            } else {
                window.__lastSelectedElement = payload;
            }

            // Dejar el modo de inspección pero mantener resaltado fijo
            window.__fittsMode = 'none';
            tagBadge.style.display = 'none';
            return;
        }

        if (window.__fittsMode === 'pick_start') {
            e.preventDefault();
            e.stopPropagation();

            var scrollX = window.scrollX || window.pageXOffset;
            var scrollY = window.scrollY || window.pageYOffset;
            var startPayload = {
                x: Math.round(e.clientX),
                y: Math.round(e.clientY),
                page_x: Math.round(e.pageX),
                page_y: Math.round(e.pageY)
            };

            startDot.style.left = (e.clientX + scrollX) + 'px';
            startDot.style.top = (e.clientY + scrollY) + 'px';
            startDot.style.display = 'block';

            if (window.fittsBridge && window.fittsBridge.onStartPointSelected) {
                window.fittsBridge.onStartPointSelected(JSON.stringify(startPayload));
            } else {
                window.__lastStartPoint = startPayload;
            }

            window.__fittsMode = 'none';
            return;
        }
    }, true);

    window.fittsSetMode = function(mode) {
        window.__fittsMode = mode;
        if (mode === 'none') {
            highlightBox.style.display = 'none';
            tagBadge.style.display = 'none';
        }
    };

    window.fittsClearHighlights = function() {
        highlightBox.style.display = 'none';
        tagBadge.style.display = 'none';
        startDot.style.display = 'none';
        var marked = document.querySelectorAll('[data-fitts-target]');
        marked.forEach(function(m) { m.removeAttribute('data-fitts-target'); });
    };

    window.fittsHighlightElementBySelector = function(selector) {
        try {
            var el = document.querySelector(selector);
            if (el) {
                var rect = el.getBoundingClientRect();
                var scrollX = window.scrollX || window.pageXOffset;
                var scrollY = window.scrollY || window.pageYOffset;
                highlightBox.style.left = (rect.left + scrollX) + 'px';
                highlightBox.style.top = (rect.top + scrollY) + 'px';
                highlightBox.style.width = rect.width + 'px';
                highlightBox.style.height = rect.height + 'px';
                highlightBox.style.display = 'block';
                return true;
            }
        } catch(e) {}
        return false;
    };
})();
"""

# SCRIPT USUARIO: Marcador invisible y Detector de Clics
JS_USUARIO_RUNNER = r"""
(function() {
    window.__fittsUserActive = false;
    window.__fittsTargetSelector = '';
    window.__fittsTargetId = '';
    window.__fittsCurrentTarget = null;
    window.__fittsStartTime = 0;

    // Función para vincular el marcador invisible al elemento objetivo
    window.fittsArmTask = function(selector, targetId) {
        window.__fittsTargetSelector = selector;
        window.__fittsTargetId = targetId || 'tarea_fitts';
        window.__fittsCurrentTarget = null;

        try {
            var el = document.querySelector(selector);
            if (el) {
                // Se asigna el marcador de forma invisible (sin modificar estilos ni clases visibles)
                el.setAttribute('data-fitts-target', window.__fittsTargetId);
                window.__fittsCurrentTarget = el;
                var rect = el.getBoundingClientRect();
                return {
                    found: true,
                    x: Math.round(rect.left),
                    y: Math.round(rect.top),
                    width: Math.round(rect.width),
                    height: Math.round(rect.height)
                };
            }
        } catch (e) {
            console.warn('Error localizando selector:', e);
        }
        return { found: false };
    };

    // Iniciar cronometraje de la tarea
    window.fittsStartTask = function() {
        window.__fittsUserActive = true;
        window.__fittsStartTime = performance.now();
    };

    // Parar la tarea
    window.fittsStopTask = function() {
        window.__fittsUserActive = false;
    };

    // Obtener la posición actual del objetivo (útil si la web hizo scroll)
    window.fittsGetTargetRect = function() {
        if (window.__fittsCurrentTarget) {
            var rect = window.__fittsCurrentTarget.getBoundingClientRect();
            return {
                found: true,
                x: Math.round(rect.left),
                y: Math.round(rect.top),
                width: Math.round(rect.width),
                height: Math.round(rect.height)
            };
        }
        return { found: false };
    };

    // Interceptor global de clics en la fase de captura
    if (!window.__fittsClickIntercepted) {
        window.__fittsClickIntercepted = true;
        window.addEventListener('click', function(e) {
            if (!window.__fittsUserActive) return;

            var now = performance.now();
            var duration = now - window.__fittsStartTime;
            var clickedEl = e.target;
            var targetEl = window.__fittsCurrentTarget;

            var hit = false;
            if (targetEl) {
                if (clickedEl === targetEl || targetEl.contains(clickedEl)) {
                    hit = true;
                } else {
                    // Verificación secundaria: ¿el clic cayó dentro del bounding box del objetivo?
                    var rect = targetEl.getBoundingClientRect();
                    if (e.clientX >= rect.left && e.clientX <= rect.right &&
                        e.clientY >= rect.top && e.clientY <= rect.bottom) {
                        hit = true;
                    }
                }
            }

            var eventData = {
                hit: hit,
                duration_ms: Math.round(duration),
                click_x: Math.round(e.clientX),
                click_y: Math.round(e.clientY),
                target_found: !!targetEl
            };

            // Prevenir acción por defecto si fue el objetivo para evitar que la página navegue lejos durante la prueba
            if (hit) {
                e.preventDefault();
                e.stopPropagation();
                window.__fittsUserActive = false;
            }

            if (window.fittsUserBridge && window.fittsUserBridge.onTargetClicked) {
                window.fittsUserBridge.onTargetClicked(JSON.stringify(eventData));
            } else {
                window.__lastUserClick = eventData;
            }
        }, true);
    }
})();
"""
