"""
model/fitts_web_scripts.py — Scripts JavaScript inyectables para QWebEngineView
=============================================================================
Provee la lógica del lado del cliente web para:
1. TESTER: Inspeccionar elementos del DOM, visualizarlos con overlay fijo,
   extraer selectores CSS únicos, coordenadas reales (boundingClientRect) y
   definir punto de inicio.
2. USUARIO: Inyectar marcadores de tareas objetivo de manera 100% invisible,
   monitorear su posición en pantalla y detectar clics de interacción para
   medir tiempos de movimiento (Ley de Fitts).
"""

# Script para qwebchannel (versión embebida de respaldo)
QWEBCHANNEL_JS = r"""
"use strict";
var QWebChannel = function(transport, initCallback) {
    if (typeof transport !== "object" || typeof transport.send !== "function") {
        return;
    }
    var channel = this;
    this.transport = transport;
    this.registeredObjects = {};
    this.objects = {};
    this.send = function(data) { channel.transport.send(JSON.stringify(data)); };
    this.transport.onmessage = function(message) {
        var data = message.data;
        if (typeof data === "string") data = JSON.parse(data);
        if (data.type === 1) channel.handleSignal(data);
        else if (data.type === 2) channel.handleResponse(data);
        else if (data.type === 3) channel.handlePropertyUpdate(data);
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
        if (object) object.signalEmitted(message.signal, message.args);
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
            if (object) object.propertyUpdate(data.signals, data.properties);
        }
    };
    this.send({type: 0});
};
"""

# SCRIPT TESTER: Inspector de DOM con overlay 'position: fixed' y alta precisión
JS_TESTER_INSPECTOR = r"""
(function() {
    window.__fittsMode = window.__fittsMode || 'none';
    window.__lastSelectedElement = null;
    window.__lastStartPoint = null;

    // Obtener o crear overlay de resaltado (position: fixed para no depender de scrolls ni body)
    var highlightBox = document.getElementById('__fitts_highlight_box');
    if (!highlightBox) {
        highlightBox = document.createElement('div');
        highlightBox.id = '__fitts_highlight_box';
        highlightBox.style.position = 'fixed';
        highlightBox.style.pointerEvents = 'none';
        highlightBox.style.border = '2px solid #0A66C2';
        highlightBox.style.backgroundColor = 'rgba(10, 102, 194, 0.20)';
        highlightBox.style.zIndex = '2147483646';
        highlightBox.style.display = 'none';
        highlightBox.style.boxSizing = 'border-box';
        highlightBox.style.transition = 'all 0.05s ease';
        (document.body || document.documentElement).appendChild(highlightBox);
    }

    var tagBadge = document.getElementById('__fitts_tag_badge');
    if (!tagBadge) {
        tagBadge = document.createElement('div');
        tagBadge.id = '__fitts_tag_badge';
        tagBadge.style.position = 'fixed';
        tagBadge.style.pointerEvents = 'none';
        tagBadge.style.backgroundColor = '#0A66C2';
        tagBadge.style.color = '#FFFFFF';
        tagBadge.style.fontFamily = 'monospace, sans-serif';
        tagBadge.style.fontSize = '12px';
        tagBadge.style.fontWeight = 'bold';
        tagBadge.style.padding = '3px 8px';
        tagBadge.style.borderRadius = '4px';
        tagBadge.style.boxShadow = '0 2px 8px rgba(0,0,0,0.3)';
        tagBadge.style.zIndex = '2147483647';
        tagBadge.style.display = 'none';
        tagBadge.style.whiteSpace = 'nowrap';
        (document.body || document.documentElement).appendChild(tagBadge);
    }

    var startDot = document.getElementById('__fitts_start_dot');
    if (!startDot) {
        startDot = document.createElement('div');
        startDot.id = '__fitts_start_dot';
        startDot.style.position = 'fixed';
        startDot.style.pointerEvents = 'none';
        startDot.style.width = '18px';
        startDot.style.height = '18px';
        startDot.style.borderRadius = '50%';
        startDot.style.backgroundColor = '#0A66C2';
        startDot.style.border = '3px solid #FFFFFF';
        startDot.style.boxShadow = '0 0 10px rgba(10,102,194,0.8)';
        startDot.style.zIndex = '2147483647';
        startDot.style.display = 'none';
        startDot.style.transform = 'translate(-50%, -50%)';
        (document.body || document.documentElement).appendChild(startDot);
    }

    // Selector CSS único y limpio
    function getCssSelector(el) {
        if (!(el instanceof Element)) return '';
        if (el.id) {
            return '#' + CSS.escape(el.id);
        }
        var path = [];
        var curr = el;
        while (curr && curr.nodeType === Node.ELEMENT_NODE) {
            var selector = curr.nodeName.toLowerCase();
            if (curr.id) {
                selector += '#' + CSS.escape(curr.id);
                path.unshift(selector);
                break;
            } else if (curr.className && typeof curr.className === 'string' && curr.className.trim()) {
                var firstClass = curr.className.trim().split(/\s+/)[0];
                if (firstClass && !firstClass.includes(':')) {
                    selector += '.' + CSS.escape(firstClass);
                }
            }
            var sibling = curr;
            var nth = 1;
            while (sibling = sibling.previousElementSibling) {
                if (sibling.nodeName.toLowerCase() === curr.nodeName.toLowerCase()) nth++;
            }
            if (nth > 1) selector += ':nth-of-type(' + nth + ')';
            path.unshift(selector);
            curr = curr.parentNode;
            if (!curr || curr === document.body || curr === document.documentElement) break;
        }
        return path.join(' > ');
    }

    // Manejador hover en fase de captura
    if (!window.__fittsTesterHoverAttached) {
        window.__fittsTesterHoverAttached = true;
        document.addEventListener('mouseover', function(e) {
            if (window.__fittsMode !== 'inspect_target') return;
            var el = e.target;
            if (!el || el === highlightBox || el === tagBadge || el === startDot) return;

            var rect = el.getBoundingClientRect();
            highlightBox.style.left = rect.left + 'px';
            highlightBox.style.top = rect.top + 'px';
            highlightBox.style.width = Math.max(2, rect.width) + 'px';
            highlightBox.style.height = Math.max(2, rect.height) + 'px';
            highlightBox.style.display = 'block';

            var tagText = el.tagName.toLowerCase();
            if (el.id) tagText += '#' + el.id;
            tagText += ' (' + Math.round(rect.width) + '×' + Math.round(rect.height) + ' px)';
            tagBadge.innerText = tagText;
            tagBadge.style.left = rect.left + 'px';
            tagBadge.style.top = Math.max(4, rect.top - 26) + 'px';
            tagBadge.style.display = 'block';
        }, true);
    }

    // Manejador de clics en fase de captura
    if (!window.__fittsTesterClickAttached) {
        window.__fittsTesterClickAttached = true;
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
                if (innerText.length > 60) innerText = innerText.substring(0, 57) + '...';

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
                    page_x: Math.round(rect.left + (window.scrollX || 0)),
                    page_y: Math.round(rect.top + (window.scrollY || 0)),
                    html_snippet: el.outerHTML ? el.outerHTML.substring(0, 200) : ''
                };

                el.setAttribute('data-fitts-target', 'true');
                window.__lastSelectedElement = payload;

                if (window.fittsBridge && window.fittsBridge.onElementSelected) {
                    try { window.fittsBridge.onElementSelected(JSON.stringify(payload)); } catch(err) {}
                }

                // Mantener el elemento seleccionado visible con borde permanente
                highlightBox.style.border = '3px solid #0A66C2';
                highlightBox.style.backgroundColor = 'rgba(10, 102, 194, 0.25)';
                tagBadge.innerText = '✓ OBJETIVO: ' + el.tagName.toLowerCase();
                tagBadge.style.backgroundColor = '#0F7B3F';

                window.__fittsMode = 'none';
                document.body.style.cursor = 'default';
                return;
            }

            if (window.__fittsMode === 'pick_start') {
                e.preventDefault();
                e.stopPropagation();

                var startPayload = {
                    x: Math.round(e.clientX),
                    y: Math.round(e.clientY),
                    page_x: Math.round(e.pageX),
                    page_y: Math.round(e.pageY)
                };

                startDot.style.left = e.clientX + 'px';
                startDot.style.top = e.clientY + 'px';
                startDot.style.display = 'block';

                window.__lastStartPoint = startPayload;

                if (window.fittsBridge && window.fittsBridge.onStartPointSelected) {
                    try { window.fittsBridge.onStartPointSelected(JSON.stringify(startPayload)); } catch(err) {}
                }

                window.__fittsMode = 'none';
                document.body.style.cursor = 'default';
                return;
            }
        }, true);
    }

    window.fittsSetMode = function(mode) {
        window.__fittsMode = mode;
        if (mode === 'inspect_target') {
            document.body.style.cursor = 'crosshair';
            highlightBox.style.display = 'none';
            tagBadge.style.display = 'none';
        } else if (mode === 'pick_start') {
            document.body.style.cursor = 'crosshair';
        } else {
            document.body.style.cursor = 'default';
        }
    };

    window.fittsClearHighlights = function() {
        highlightBox.style.display = 'none';
        tagBadge.style.display = 'none';
        startDot.style.display = 'none';
        window.__lastSelectedElement = null;
        window.__lastStartPoint = null;
        document.body.style.cursor = 'default';
        var marked = document.querySelectorAll('[data-fitts-target]');
        marked.forEach(function(m) { m.removeAttribute('data-fitts-target'); });
    };
})();
"""

# SCRIPT USUARIO: Marcador invisible y detector de clics ultra-robusto
JS_USUARIO_RUNNER = r"""
(function() {
    window.__fittsUserActive = false;
    window.__fittsTargetSelector = '';
    window.__fittsTargetId = '';
    window.__fittsCurrentTarget = null;
    window.__fittsStartTime = 0;
    window.__lastUserClick = null;

    window.fittsArmTask = function(selector, targetId) {
        window.__fittsTargetSelector = selector;
        window.__fittsTargetId = targetId || 'tarea_fitts';
        window.__fittsCurrentTarget = null;
        window.__lastUserClick = null;

        try {
            var el = document.querySelector(selector);
            if (el) {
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
        } catch (e) {}
        return { found: false };
    };

    window.fittsStartTask = function() {
        window.__fittsUserActive = true;
        window.__fittsStartTime = performance.now();
        window.__lastUserClick = null;
    };

    window.fittsStopTask = function() {
        window.__fittsUserActive = false;
    };

    if (!window.__fittsUserClickAttached) {
        window.__fittsUserClickAttached = true;
        document.addEventListener('click', function(e) {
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

            window.__lastUserClick = eventData;
            window.__fittsUserActive = false;

            if (hit) {
                e.preventDefault();
                e.stopPropagation();
            }

            if (window.fittsUserBridge && window.fittsUserBridge.onTargetClicked) {
                try { window.fittsUserBridge.onTargetClicked(JSON.stringify(eventData)); } catch(err) {}
            }
        }, true);
    }
})();
"""
