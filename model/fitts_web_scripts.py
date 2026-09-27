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

    // Obtener o crear overlay de resaltado (position: absolute en coords de
    // PÁGINA, anclado a documentElement → los overlays se mueven CON el scroll)
    function pageOrigin() {
        return {
            x: window.scrollX || window.pageXOffset || 0,
            y: window.scrollY || window.pageYOffset || 0
        };
    }

    var highlightBox = document.getElementById('__fitts_highlight_box');
    if (!highlightBox) {
        highlightBox = document.createElement('div');
        highlightBox.id = '__fitts_highlight_box';
        highlightBox.style.position = 'absolute';
        highlightBox.style.pointerEvents = 'none';
        highlightBox.style.border = '2px solid #0A66C2';
        highlightBox.style.backgroundColor = 'rgba(10, 102, 194, 0.20)';
        highlightBox.style.zIndex = '2147483646';
        highlightBox.style.display = 'none';
        highlightBox.style.boxSizing = 'border-box';
        highlightBox.style.transition = 'all 0.05s ease';
        document.documentElement.appendChild(highlightBox);
    }

    var tagBadge = document.getElementById('__fitts_tag_badge');
    if (!tagBadge) {
        tagBadge = document.createElement('div');
        tagBadge.id = '__fitts_tag_badge';
        tagBadge.style.position = 'absolute';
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
        document.documentElement.appendChild(tagBadge);
    }

    var startDot = document.getElementById('__fitts_start_dot');
    if (!startDot) {
        startDot = document.createElement('div');
        startDot.id = '__fitts_start_dot';
        startDot.style.position = 'absolute';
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
        document.documentElement.appendChild(startDot);
    }

    var svgOverlay = document.getElementById('__fitts_svg_overlay');
    if (!svgOverlay) {
        svgOverlay = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svgOverlay.id = '__fitts_svg_overlay';
        svgOverlay.style.position = 'absolute';
        svgOverlay.style.top = '0';
        svgOverlay.style.left = '0';
        svgOverlay.style.pointerEvents = 'none';
        svgOverlay.style.zIndex = '2147483645';
        svgOverlay.style.display = 'none';
        document.documentElement.appendChild(svgOverlay);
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
            if (!el || el === highlightBox || el === tagBadge || el === startDot || el === svgOverlay) return;
            
            var interactive = el.closest('button, a, input, select, textarea, [role="button"], [role="link"], [tabindex]');
            if (interactive) { el = interactive; }

            var rect = el.getBoundingClientRect();
            var org = pageOrigin();
            var pgX = rect.left + org.x;
            var pgY = rect.top + org.y;
            highlightBox.style.left = pgX + 'px';
            highlightBox.style.top = pgY + 'px';
            highlightBox.style.width = Math.max(2, rect.width) + 'px';
            highlightBox.style.height = Math.max(2, rect.height) + 'px';
            highlightBox.style.display = 'block';

            var tagText = el.tagName.toLowerCase();
            if (el.id) tagText += '#' + el.id;
            tagText += ' (' + Math.round(rect.width) + '×' + Math.round(rect.height) + ' px)';
            tagBadge.innerText = tagText;
            tagBadge.style.left = pgX + 'px';
            tagBadge.style.top = Math.max(4, pgY - 26) + 'px';
            tagBadge.style.display = 'block';
        }, true);
    }

    // Bloquear eventos interactivos (navegación por JS, focus, etc.)
    function eatTesterEvent(e) {
        if (window.__fittsMode !== 'none') {
            e.preventDefault();
            e.stopPropagation();
        }
    }
    if (!window.__fittsTesterBlockersAttached) {
        window.__fittsTesterBlockersAttached = true;
        document.addEventListener('mousedown', eatTesterEvent, true);
        document.addEventListener('mouseup', eatTesterEvent, true);
        document.addEventListener('pointerdown', eatTesterEvent, true);
        document.addEventListener('pointerup', eatTesterEvent, true);
        document.addEventListener('dblclick', eatTesterEvent, true);
    }

    // Manejador de clics en fase de captura
    if (!window.__fittsTesterClickAttached) {
        window.__fittsTesterClickAttached = true;
        document.addEventListener('click', function(e) {
            if (window.__fittsMode === 'none') return;

            e.preventDefault();
            e.stopPropagation();

            if (window.__fittsMode === 'inspect_target') {
                var el = e.target;
                if (!el || el === highlightBox || el === tagBadge || el === startDot || el === svgOverlay) return;
                
                var interactive = el.closest('button, a, input, select, textarea, [role="button"], [role="link"], [tabindex]');
                if (interactive) { el = interactive; }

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
                var startPayload = {
                    x: Math.round(e.clientX),
                    y: Math.round(e.clientY),
                    page_x: Math.round(e.pageX),
                    page_y: Math.round(e.pageY)
                };

                startDot.style.left = startPayload.page_x + 'px';
                startDot.style.top = startPayload.page_y + 'px';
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
        if (svgOverlay) svgOverlay.style.display = 'none';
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
        if (svgOverlay) svgOverlay.style.display = 'none';
        
        var oldContainer = document.getElementById('__fitts_feedback_container');
        if (oldContainer) oldContainer.remove();

        window.__fittsLastFeedback = null;
        window.__lastSelectedElement = null;
        window.__lastStartPoint = null;
        document.body.style.cursor = 'default';
        var marked = document.querySelectorAll('[data-fitts-target]');
        marked.forEach(function(m) { m.removeAttribute('data-fitts-target'); });
    };

    // Re-renderizar feedback al cambiar el tamaño de la ventana/documento
    if (!window.__fittsResizeAttached) {
        window.__fittsResizeAttached = true;
        window.addEventListener('resize', function() {
            if (window.__fittsLastFeedback) {
                window.fittsRenderFeedback.apply(null, window.__fittsLastFeedback);
            }
        });
    }

    // NOTA: todas las coordenadas recibidas son de PÁGINA (absolutas),
    // para que los overlays se muevan junto con el contenido al hacer scroll.
    window.fittsRenderFeedback = function(startX, startY, targetX, targetY, targetW, targetH, aDist, wVal) {
        window.__fittsLastFeedback = [startX, startY, targetX, targetY, targetW, targetH, aDist, wVal];

        var oldContainer = document.getElementById('__fitts_feedback_container');
        if (oldContainer) oldContainer.remove();

        var container = document.createElement('div');
        container.id = '__fitts_feedback_container';
        container.style.position = 'absolute';
        container.style.top = '0';
        container.style.left = '0';
        container.style.pointerEvents = 'none';
        container.style.zIndex = '2147483646';
        document.documentElement.appendChild(container);

        function createBadge(text, x, y, bgColor, color) {
            var b = document.createElement('div');
            b.innerText = text;
            b.style.position = 'absolute';
            b.style.left = x + 'px';
            b.style.top = y + 'px';
            b.style.backgroundColor = bgColor;
            b.style.color = color || '#FFF';
            b.style.padding = '3px 8px';
            b.style.borderRadius = '4px';
            b.style.fontFamily = 'monospace, sans-serif';
            b.style.fontSize = '14px';
            b.style.fontWeight = 'bold';
            b.style.boxShadow = '0 2px 8px rgba(0,0,0,0.3)';
            b.style.whiteSpace = 'nowrap';
            b.style.transform = 'translate(-50%, -50%)';
            container.appendChild(b);
            return b;
        }

        highlightBox.style.left = targetX + 'px';
        highlightBox.style.top = targetY + 'px';
        highlightBox.style.width = targetW + 'px';
        highlightBox.style.height = targetH + 'px';
        highlightBox.style.border = '2px solid #D32F2F'; 
        highlightBox.style.backgroundColor = 'rgba(211, 47, 47, 0.15)'; 
        highlightBox.style.display = 'block';

        tagBadge.style.display = 'none';

        startDot.style.left = startX + 'px';
        startDot.style.top = startY + 'px';
        startDot.style.display = 'block';

        var startB = createBadge('INICIO', startX + 45, startY, '#0A66C2');
        
        var dimB = createBadge(Math.round(targetW) + ' × ' + Math.round(targetH) + ' px', targetX + targetW / 2 + 55, targetY + targetH + 20, '#333333');
        var wB = createBadge('W=' + wVal.toFixed(1) + 'px', targetX + targetW / 2 - 55, targetY + targetH + 20, '#D97706'); 

        var targetCX = targetX + targetW / 2;
        var targetCY = targetY + targetH / 2;
        var midX = (startX + targetCX) / 2;
        var midY = (startY + targetCY) / 2;
        
        var aB = createBadge('A=' + Math.round(aDist) + 'px', midX, midY, '#1F2937'); 

        if (svgOverlay) {
            svgOverlay.innerHTML = '';
            // El SVG cubre TODO el documento para anclar la línea a la página
            var docW = Math.max(
                document.documentElement.scrollWidth,
                document.body ? document.body.scrollWidth : 0
            );
            var docH = Math.max(
                document.documentElement.scrollHeight,
                document.body ? document.body.scrollHeight : 0
            );
            svgOverlay.style.display = 'block';
            svgOverlay.setAttribute('width', docW);
            svgOverlay.setAttribute('height', docH);
            svgOverlay.style.width = docW + 'px';
            svgOverlay.style.height = docH + 'px';

            var line = document.createElementNS("http://www.w3.org/2000/svg", "line");
            line.setAttribute("x1", startX);
            line.setAttribute("y1", startY);
            line.setAttribute("x2", targetCX);
            line.setAttribute("y2", targetCY);
            line.setAttribute("stroke", "#1F2937");
            line.setAttribute("stroke-width", "2");
            line.setAttribute("stroke-dasharray", "5,5");
            svgOverlay.appendChild(line);
            
            var circleStart = document.createElementNS("http://www.w3.org/2000/svg", "circle");
            circleStart.setAttribute("cx", startX);
            circleStart.setAttribute("cy", startY);
            circleStart.setAttribute("r", "4");
            circleStart.setAttribute("fill", "#0A66C2");
            svgOverlay.appendChild(circleStart);
            
            var circleEnd = document.createElementNS("http://www.w3.org/2000/svg", "circle");
            circleEnd.setAttribute("cx", targetCX);
            circleEnd.setAttribute("cy", targetCY);
            circleEnd.setAttribute("r", "4");
            circleEnd.setAttribute("fill", "#1F2937");
            svgOverlay.appendChild(circleEnd);
        }
        
        window.__fittsMode = 'none';
    };

    // Función auxiliar para resolver el elemento objetivo en base a todos los atributos guardados
    function findFittsTarget(taskInfo, targetId) {
        if (!taskInfo) return null;
        var org = pageOrigin();

        var selector = taskInfo.selector_css || taskInfo.selector || '';
        var elemInfo = taskInfo.elemento_info || {};
        var expectedTag = (elemInfo.tag || taskInfo.tag || '').toUpperCase();
        var expectedId = (elemInfo.id || taskInfo.id || '').trim();
        var expectedText = (elemInfo.text || taskInfo.text || '').trim();
        var targetPageX = taskInfo.obj_page_x !== undefined ? taskInfo.obj_page_x : (taskInfo.page_x !== undefined ? taskInfo.page_x : taskInfo.obj_x);
        var targetPageY = taskInfo.obj_page_y !== undefined ? taskInfo.obj_page_y : (taskInfo.page_y !== undefined ? taskInfo.page_y : taskInfo.obj_y);
        var targetW = taskInfo.obj_w || taskInfo.width || 10;
        var targetH = taskInfo.obj_h || taskInfo.height || 10;
        var target_id = targetId || taskInfo.target_id || '';

        var targetEl = null;

        // 1. Intentar selector CSS exacto
        if (selector) {
            try {
                targetEl = document.querySelector(selector);
                if (targetEl && (!targetEl.id || !targetEl.id.startsWith('__fitts_'))) return targetEl;
            } catch (e) {}
        }

        // 2. Intentar por ID
        if (expectedId) {
            try {
                targetEl = document.getElementById(expectedId) || document.querySelector('#' + CSS.escape(expectedId));
                if (targetEl && (!targetEl.id || !targetEl.id.startsWith('__fitts_'))) return targetEl;
            } catch (e) {}
        }

        // 3. Intentar por atributo data-fitts-target
        if (target_id) {
            try {
                targetEl = document.querySelector('[data-fitts-target="' + target_id + '"]');
                if (targetEl) return targetEl;
            } catch (e) {}
        }

        // 4. Intentar por Coordenadas en la Página (elementFromPoint)
        if (targetPageX !== undefined && targetPageY !== undefined) {
            try {
                var cx = targetPageX + (targetW / 2) - org.x;
                var cy = targetPageY + (targetH / 2) - org.y;
                if (cx >= 0 && cy >= 0 && cx <= window.innerWidth && cy <= window.innerHeight) {
                    var elPoint = document.elementFromPoint(cx, cy);
                    if (elPoint && (!elPoint.id || !elPoint.id.startsWith('__fitts_'))) {
                        if (expectedTag) {
                            var matchTag = elPoint.closest(expectedTag.toLowerCase());
                            if (matchTag) return matchTag;
                        }
                        return elPoint;
                    }
                }
            } catch (e) {}
        }

        // 5. Intentar por Etiqueta (Tag) + Texto exacto y proximidad estricta
        if (expectedTag && expectedText && expectedText.length >= 2) {
            try {
                var tagToSearch = expectedTag.toLowerCase();
                var candidates = document.querySelectorAll(tagToSearch);
                var normExpectedText = expectedText.toLowerCase();

                for (var i = 0; i < candidates.length; i++) {
                    var cand = candidates[i];
                    if (cand.id && cand.id.startsWith('__fitts_')) continue;
                    var candText = (cand.innerText || cand.textContent || '').trim().toLowerCase();

                    if (candText === normExpectedText || candText.includes(normExpectedText) || normExpectedText.includes(candText)) {
                        if (targetPageX !== undefined && targetPageY !== undefined) {
                            var rect = cand.getBoundingClientRect();
                            var candPgX = rect.left + org.x;
                            var candPgY = rect.top + org.y;
                            var d = Math.hypot(candPgX - targetPageX, candPgY - targetPageY);
                            if (d < 150) {
                                return cand;
                            }
                        } else {
                            return cand;
                        }
                    }
                }
            } catch (e) {}
        }

        return null;
    }

    window.fittsLoadTaskForEdit = function(taskJson) {
        try {
            var task = typeof taskJson === 'string' ? JSON.parse(taskJson) : taskJson;
            var org = pageOrigin();
            var targetEl = findFittsTarget(task, 'true');

            var targetX = (task.obj_page_x !== undefined) ? task.obj_page_x : task.obj_x;
            var targetY = (task.obj_page_y !== undefined) ? task.obj_page_y : task.obj_y;
            var targetW = task.obj_w || 10;
            var targetH = task.obj_h || 10;
            var startX = (task.ini_page_x !== undefined) ? task.ini_page_x : task.ini_x;
            var startY = (task.ini_page_y !== undefined) ? task.ini_page_y : task.ini_y;

            if (targetEl) {
                var rect = targetEl.getBoundingClientRect();
                targetX = Math.round(rect.left + org.x);
                targetY = Math.round(rect.top + org.y);
                targetW = Math.max(1, Math.round(rect.width));
                targetH = Math.max(1, Math.round(rect.height));
                targetEl.setAttribute('data-fitts-target', 'true');
                
                // Desplazamiento suave para enfocar el elemento en el navegador
                targetEl.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
            } else if (targetY !== undefined && targetY > 0) {
                window.scrollTo({
                    top: Math.max(0, targetY - 150),
                    behavior: 'smooth'
                });
            }

            var aDist = task.A || Math.hypot((targetX + targetW/2) - startX, (targetY + targetH/2) - startY);
            var wVal = task.W || Math.min(targetW, targetH);

            window.fittsRenderFeedback(startX, startY, targetX, targetY, targetW, targetH, aDist, wVal);

            return {
                targetX: targetX,
                targetY: targetY,
                targetW: targetW,
                targetH: targetH,
                startX: startX,
                startY: startY,
                found: !!targetEl
            };
        } catch(err) {
            console.error('Error in fittsLoadTaskForEdit:', err);
            return null;
        }
    };
})();
"""

# SCRIPT USUARIO: Marcador invisible y detector de clics ultra-robusto
JS_USUARIO_RUNNER = r"""
(function() {
    // Inicializar estado SOLO la primera vez. El IIFE se re-ejecuta en cada
    // loadFinished (vía _on_pagina_cargada); reiniciar aquí mataría la
    // medición activa si el sitio dispara una navegación/loadFinished extra
    // (redirects, locale, consent) a mitad de la tarea.
    if (!window.__fittsRunnerInit) {
        window.__fittsUserActive = false;
        window.__fittsTargetSelector = '';
        window.__fittsTargetId = '';
        window.__fittsTargetData = null;
        window.__fittsCurrentTarget = null;
        window.__fittsStartTime = 0;
        window.__lastUserClick = null;
        window.__fittsTrajectory = [];
        window.__fittsTotalClicks = 0;
        window.__fittsRunnerInit = true;
    }

    function pageOrigin() {
        return {
            x: window.scrollX || window.pageXOffset || 0,
            y: window.scrollY || window.pageYOffset || 0
        };
    }

    // Función de localización estricta del objetivo específico guardado
    function findUserTarget(taskInfo, targetId) {
        if (!taskInfo) return null;
        var org = pageOrigin();

        var selector = taskInfo.selector_css || taskInfo.selector || '';
        var elemInfo = taskInfo.elemento_info || {};
        var expectedTag = (elemInfo.tag || taskInfo.tag || '').toUpperCase();
        var expectedId = (elemInfo.id || taskInfo.id || '').trim();
        var expectedText = (elemInfo.text || taskInfo.text || '').trim();
        var targetPageX = taskInfo.obj_page_x !== undefined ? taskInfo.obj_page_x : (taskInfo.page_x !== undefined ? taskInfo.page_x : taskInfo.obj_x);
        var targetPageY = taskInfo.obj_page_y !== undefined ? taskInfo.obj_page_y : (taskInfo.page_y !== undefined ? taskInfo.page_y : taskInfo.obj_y);
        var targetW = taskInfo.obj_w || taskInfo.width || 10;
        var targetH = taskInfo.obj_h || taskInfo.height || 10;
        var target_id = targetId || taskInfo.target_id || '';

        var targetEl = null;

        // 1. Selector CSS exacto guardado
        if (selector) {
            try {
                targetEl = document.querySelector(selector);
                if (targetEl && (!targetEl.id || !targetEl.id.startsWith('__fitts_'))) return targetEl;
            } catch (e) {}
        }

        // 2. ID exacto guardado
        if (expectedId) {
            try {
                targetEl = document.getElementById(expectedId) || document.querySelector('#' + CSS.escape(expectedId));
                if (targetEl && (!targetEl.id || !targetEl.id.startsWith('__fitts_'))) return targetEl;
            } catch (e) {}
        }

        // 3. Atributo data-fitts-target si ya fue marcado previamente
        if (target_id) {
            try {
                targetEl = document.querySelector('[data-fitts-target="' + target_id + '"]');
                if (targetEl) return targetEl;
            } catch (e) {}
        }

        // 4. Elemento ubicado exactamente en las coordenadas de página guardadas (elementFromPoint)
        if (targetPageX !== undefined && targetPageY !== undefined) {
            try {
                var cx = targetPageX + (targetW / 2) - org.x;
                var cy = targetPageY + (targetH / 2) - org.y;
                if (cx >= 0 && cy >= 0 && cx <= window.innerWidth && cy <= window.innerHeight) {
                    var elPoint = document.elementFromPoint(cx, cy);
                    if (elPoint && (!elPoint.id || !elPoint.id.startsWith('__fitts_'))) {
                        if (expectedTag) {
                            var matchTag = elPoint.closest(expectedTag.toLowerCase());
                            if (matchTag) return matchTag;
                        }
                        return elPoint;
                    }
                }
            } catch (e) {}
        }

        // 5. Búsqueda por Etiqueta + Texto exacto Y proximidad estricta a las coordenadas guardadas
        if (expectedTag && expectedText && expectedText.length >= 2) {
            try {
                var tagToSearch = expectedTag.toLowerCase();
                var candidates = document.querySelectorAll(tagToSearch);
                var normExpectedText = expectedText.toLowerCase();

                for (var i = 0; i < candidates.length; i++) {
                    var cand = candidates[i];
                    if (cand.id && cand.id.startsWith('__fitts_')) continue;
                    var candText = (cand.innerText || cand.textContent || '').trim().toLowerCase();

                    if (candText === normExpectedText || candText.includes(normExpectedText) || normExpectedText.includes(candText)) {
                        if (targetPageX !== undefined && targetPageY !== undefined) {
                            var rect = cand.getBoundingClientRect();
                            var candPgX = rect.left + org.x;
                            var candPgY = rect.top + org.y;
                            var d = Math.hypot(candPgX - targetPageX, candPgY - targetPageY);
                            if (d < 150) {
                                return cand;
                            }
                        } else {
                            return cand;
                        }
                    }
                }
            } catch (e) {}
        }

        return null;
    }

    window.fittsArmTask = function(taskOrSelector, targetId) {
        var info = {};
        if (typeof taskOrSelector === 'string') {
            info = { selector: taskOrSelector, selector_css: taskOrSelector };
        } else if (typeof taskOrSelector === 'object' && taskOrSelector !== null) {
            info = taskOrSelector;
        }

        var effectiveTargetId = targetId || info.target_id || 'tarea_fitts';
        info.target_id = effectiveTargetId;
        window.__fittsTargetId = effectiveTargetId;
        window.__fittsTargetSelector = info.selector_css || info.selector || '';
        window.__fittsTargetData = info;
        window.__fittsCurrentTarget = null;
        window.__lastUserClick = null;

        var el = findUserTarget(info, effectiveTargetId);
        if (el) {
            el.setAttribute('data-fitts-target', effectiveTargetId);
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
        return { found: false };
    };

    window.__fittsCountdownActive = false;
    window.__fittsTargetScrollX = 0;
    window.__fittsTargetScrollY = 0;

    window.fittsSetCountdownMode = function(active, sx, sy) {
        window.__fittsCountdownActive = !!active;
        if (active) {
            window.__fittsTargetScrollX = (typeof sx === 'number') ? sx : (window.scrollX || window.pageXOffset || 0);
            window.__fittsTargetScrollY = (typeof sy === 'number') ? sy : (window.scrollY || window.pageYOffset || 0);
            window.scrollTo(window.__fittsTargetScrollX, window.__fittsTargetScrollY);
        }
    };

    window.fittsStartTask = function(initialClicks) {
        window.__fittsUserActive = true;
        window.__fittsCountdownActive = false;
        window.__fittsStartTime = performance.now();
        window.__lastUserClick = null;
        window.__fittsTrajectory = [];
        window.__fittsTotalClicks = (typeof initialClicks === 'number') ? initialClicks : 0;
    };

    window.fittsStopTask = function() {
        window.__fittsUserActive = false;
        window.__fittsCountdownActive = false;
    };

    window.fittsLockScroll = function(lock) {
        window.fittsSetCountdownMode(lock);
        return false;
    };

    if (!window.__fittsScrollBlockAttached) {
        window.__fittsScrollBlockAttached = true;
        // Durante el countdown de 5s se mantiene fijo el scroll fijado por el tester
        function guardScroll(e) {
            if (!window.__fittsCountdownActive) return;
            if (e.cancelable) e.preventDefault();
            e.stopImmediatePropagation();
            e.stopPropagation();
        }
        ['wheel', 'mousewheel', 'touchmove', 'gesturestart'].forEach(function(t) {
            window.addEventListener(t, guardScroll, { passive: false, capture: true });
        });
        window.addEventListener('scroll', function(e) {
            if (window.__fittsCountdownActive) {
                window.scrollTo(window.__fittsTargetScrollX, window.__fittsTargetScrollY);
            }
        }, { passive: true, capture: true });
        window.addEventListener('keydown', function(e) {
            if (!window.__fittsCountdownActive) return;
            var k = e.key;
            if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
                 'PageUp', 'PageDown', 'Home', 'End', ' ', 'Spacebar'].indexOf(k) !== -1) {
                if (e.cancelable) e.preventDefault();
                e.stopImmediatePropagation();
                e.stopPropagation();
            }
        }, true);
    }

    if (!window.__fittsUserBlockersAttached) {
        window.__fittsUserBlockersAttached = true;
        // Prevenir envío accidental de formularios y menús contextuales durante la prueba
        window.addEventListener('submit', function(e) {
            if (window.__fittsUserActive || window.__fittsCountdownActive) {
                if (e.cancelable) e.preventDefault();
                e.stopImmediatePropagation();
                e.stopPropagation();
            }
        }, true);
        window.addEventListener('contextmenu', function(e) {
            if (window.__fittsUserActive || window.__fittsCountdownActive) {
                if (e.cancelable) e.preventDefault();
            }
        }, true);
    }

    if (!window.__fittsUserMoveAttached) {
        window.__fittsUserMoveAttached = true;
        function registrarMovimiento(e) {
            if (!window.__fittsUserActive) return;
            // Dedupe: Chromium dispara mousemove Y pointermove para el mismo
            // evento; quedarse solo con el de mouse (los otros ya cubren touch).
            if (e.type === 'pointermove' && (!e.pointerType || e.pointerType === 'mouse')) return;
            var now = performance.now();
            var duration = now - window.__fittsStartTime;
            var last = window.__fittsTrajectory[window.__fittsTrajectory.length - 1];
            var movedPx = last ? Math.abs(e.clientX - last.x) + Math.abs(e.clientY - last.y) : 9999;
            var dtMs = last ? Math.abs(now - last.t * 1000.0) : 9999;
            // Registrar TODO movimiento real (>=2 CSS px de distancia) y puntos
            // periódicos de reposo (60 ms) para no perder trazos veloces.
            if (!last || movedPx >= 2 || dtMs >= 60) {
                window.__fittsTrajectory.push({
                    x: Math.round(e.clientX),
                    y: Math.round(e.clientY),
                    page_x: Math.round(e.pageX),
                    page_y: Math.round(e.pageY),
                    t: Math.round(duration) / 1000.0 // Segundos para Fitts
                });
            }
        }
        document.addEventListener('mousemove', registrarMovimiento, true);
        document.addEventListener('pointermove', registrarMovimiento, true);
    }

    if (!window.__fittsUserClickAttached) {
        window.__fittsUserClickAttached = true;
        // 'click' va aparte: primero medimos el resultado, luego anulamos el
        // evento por completo (stopImmediatePropagation bloquea handlers de
        // la página que intenten navegar o activar el botón/enlace).
        window.addEventListener('click', function(e) {
            if (!window.__fittsUserActive) return;

            var now = performance.now();
            var duration = now - window.__fittsStartTime;
            var clickedEl = e.target;
            var targetEl = window.__fittsCurrentTarget;
            var targetInfo = window.__fittsTargetData || {};

            // Re-resolver el objetivo: si el DOM cambió (o el nodo se reemplazó)
            // durante la tarea, __fittsCurrentTarget puede apuntar a un elemento
            // desmontado. Re-consultar con findUserTarget evita falsos MISS.
            if (!targetEl || !targetEl.isConnected) {
                targetEl = findUserTarget(targetInfo, window.__fittsTargetId);
                if (targetEl) window.__fittsCurrentTarget = targetEl;
            }
            if (targetEl && (!targetEl.isConnected || targetEl.getAttribute('data-fitts-target') !== window.__fittsTargetId)) {
                try {
                    var marked = document.querySelector('[data-fitts-target="' + window.__fittsTargetId + '"]');
                    if (marked) {
                        targetEl = marked;
                        window.__fittsCurrentTarget = marked;
                    }
                } catch (e) {}
            }

            var hit = false;

            // 1. El clic fue directamente sobre el elemento objetivo guardado o dentro de él
            if (targetEl) {
                if (clickedEl === targetEl || targetEl.contains(clickedEl) || (clickedEl && typeof clickedEl.contains === 'function' && clickedEl.contains(targetEl))) {
                    hit = true;
                } else {
                    var rect = targetEl.getBoundingClientRect();
                    var pad = 3;
                    if (e.clientX >= rect.left - pad && e.clientX <= rect.right + pad &&
                        e.clientY >= rect.top - pad && e.clientY <= rect.bottom + pad) {
                        hit = true;
                    }
                }
            }

            // 2. El elemento clickeado está marcado con el data-fitts-target de la tarea actual
            if (!hit && clickedEl && typeof clickedEl.closest === 'function') {
                var markedEl = clickedEl.closest('[data-fitts-target="' + window.__fittsTargetId + '"]');
                if (markedEl) {
                    hit = true;
                    targetEl = markedEl;
                }
            }

            // 3. El clic ocurrió dentro del área geométrica guardada del objetivo en la página
            if (!hit && targetInfo) {
                var targetPageX = targetInfo.obj_page_x !== undefined ? targetInfo.obj_page_x : (targetInfo.page_x !== undefined ? targetInfo.page_x : targetInfo.obj_x);
                var targetPageY = targetInfo.obj_page_y !== undefined ? targetInfo.obj_page_y : (targetInfo.page_y !== undefined ? targetInfo.page_y : targetInfo.obj_y);
                var targetW = targetInfo.obj_w || targetInfo.width;
                var targetH = targetInfo.obj_h || targetInfo.height;

                if (targetPageX !== undefined && targetPageY !== undefined && targetW && targetH) {
                    var clkPageX = e.pageX !== undefined ? e.pageX : (e.clientX + (window.scrollX || 0));
                    var clkPageY = e.pageY !== undefined ? e.pageY : (e.clientY + (window.scrollY || 0));
                    var tol = 4;
                    if (clkPageX >= (targetPageX - tol) && clkPageX <= (targetPageX + targetW + tol) &&
                        clkPageY >= (targetPageY - tol) && clkPageY <= (targetPageY + targetH + tol)) {
                        hit = true;
                    }
                }
            }

            window.__fittsTotalClicks++;

            var eventData = {
                hit: hit,
                duration_ms: Math.round(duration),
                click_x: Math.round(e.clientX),
                click_y: Math.round(e.clientY),
                page_x: Math.round(e.pageX),
                page_y: Math.round(e.pageY),
                target_found: !!targetEl,
                click_count: window.__fittsTotalClicks,
                trajectory: window.__fittsTrajectory
            };

            window.__lastUserClick = eventData;

            if (hit) {
                window.__fittsUserActive = false;
            }

            if (window.fittsUserBridge && window.fittsUserBridge.onTargetClicked) {
                try { window.fittsUserBridge.onTargetClicked(JSON.stringify(eventData)); } catch(err) {}
            }

            // Anular por completo la acción del elemento (navegar, abrir, enviar)
            e.preventDefault();
            e.stopImmediatePropagation();
            e.stopPropagation();
        }, true);

        // Segunda capa defensiva: si la página tenía su propio listener de 'click'
        // en window (registrado antes de nuestra inyección), insistir en anular.
        window.addEventListener('click', eatUserEvent, true);
    }
})();
"""

# SCRIPT HEATMAPPER: Genera el mapa de calor en un canvas FUERA DEL DOM
# (nunca se agrega a la página: el usuario no debe verlo mientras evalúa).
# Lógica fiel a dcmox/heatmapper: círculos negros alpha 0.12, radio 14, blur 6px,
# remapeo de intensidad al gradiente blue→cyan→lime→yellow→red a lo largo de toda la página.
# El PNG resultante queda en window.__fittsHeatmapData (dataURL).
JS_HEATMAPPER = r"""
window.fittsGenerateHeatmapper = function() {
    window.__fittsHeatmapData = null;
    var rawTrajectory = window.__fittsTrajectory || [];
    if (rawTrajectory.length < 2) return null;

    var docW = Math.max(
        document.documentElement.scrollWidth,
        document.body ? document.body.scrollWidth : 0,
        window.innerWidth
    );
    var docH = Math.max(
        document.documentElement.scrollHeight,
        document.body ? document.body.scrollHeight : 0,
        window.innerHeight
    );

    // Canvas flotante del tamaño completo de la página web
    var canvas = document.createElement('canvas');
    canvas.width = docW;
    canvas.height = docH;
    var ctx = canvas.getContext('2d');
    
    // Configurar shadowBlur para el efecto térmico (dibujar fuera del canvas y la sombra cae adentro)
    var radius = 30;
    var blur = 24;
    ctx.shadowBlur = blur;
    ctx.shadowColor = "rgba(0, 0, 0, 0.16)";
    ctx.fillStyle = "rgba(0, 0, 0, 1)";
    
    // Dibujar trayectoria
    for (var i = 0; i < rawTrajectory.length; i++) {
        var p = rawTrajectory[i];
        var px = (p.page_x !== undefined) ? p.page_x : p.x;
        var py = (p.page_y !== undefined) ? p.page_y : p.y;
        
        ctx.beginPath();
        // Dibujamos el círculo real fuera del canvas (offset = 10000)
        // Y su sombra cae en la posición real
        ctx.shadowOffsetX = 10000;
        ctx.shadowOffsetY = 10000;
        ctx.arc(px - 10000, py - 10000, radius, 0, 2 * Math.PI);
        ctx.fill();
    }
    
    // Aplicar gradiente térmico reemplazando el canal alfa negro por colores
    var levels = 256;
    var gradientCanvas = document.createElement('canvas');
    gradientCanvas.width = 1;
    gradientCanvas.height = levels;
    var gradientCtx = gradientCanvas.getContext('2d');
    var gradient = gradientCtx.createLinearGradient(0, 0, 0, levels);
    gradient.addColorStop(0.15, 'blue');
    gradient.addColorStop(0.4, 'cyan');
    gradient.addColorStop(0.6, 'lime');
    gradient.addColorStop(0.8, 'yellow');
    gradient.addColorStop(1.0, 'red');
    gradientCtx.fillStyle = gradient;
    gradientCtx.fillRect(0, 0, 1, levels);
    var gradientPixels = gradientCtx.getImageData(0, 0, 1, levels).data;

    var imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
    var pixels = imageData.data;
    var len = pixels.length / 4;
    while (len--) {
        var idx = len * 4 + 3; // Índice alpha
        var a = pixels[idx] / 255;
        if (a > 0.01) {
            var colorOffset = Math.floor(a * 255);
            if (colorOffset > 255) colorOffset = 255;
            // El color lo tomamos de gradientPixels basado en el valor alpha
            pixels[idx - 3] = gradientPixels[colorOffset * 4];
            pixels[idx - 2] = gradientPixels[colorOffset * 4 + 1];
            pixels[idx - 1] = gradientPixels[colorOffset * 4 + 2];
            // pixels[idx] (alpha) lo aumentamos para asegurar opacidad donde hay datos
            pixels[idx] = Math.min(255, pixels[idx] + 110);
        }
    }
    ctx.putImageData(imageData, 0, 0);

    try {
        window.__fittsHeatmapData = canvas.toDataURL('image/png');
        return {
            docW: docW,
            docH: docH,
            heatmap_data: window.__fittsHeatmapData
        };
    } catch (e) {
        console.error('Heatmapper: no se pudo exportar el canvas', e);
        return null;
    }
};
"""


JS_ADBLOCK = r"""
(function() {
    if (window.__fittsAdBlockInit) return;
    window.__fittsAdBlockInit = true;

    // Reglas CSS declarativas (progressive enhancement). Aunque el CSP de un
    // sitio bloquee este <style>, el ocultado inline por JS de fittsHideAds
    // funciona igual (es inmune al CSP).
    // OJO: NO se usan selectores de clase genéricos (*[class*="overlay"],
    // "modal", "popup", "cookie"...): son demasiado amplios y pueden ocultar
    // el objetivo real (botones dentro de diálogos/popups legítimos de la
    // página). Solo los patrones inequívocamente publicitarios van en CSS; el
    // resto lo decide fittsHideAds con protección de objetivo y ancestros.
    var styleId = 'fitts-adblock-css';
    var css = [
        // Anuncios / sponsored (patrones inequívocos)
        '*[class*="advert"]',
        '*[class*="ad-slot"]',
        '*[class*="ad-sense"]',
        '*[class*="adsbygoogle"]',
        '*[class*="google-ad"]',
        '*[id*="google-ads"]',
        '*[class*="doubleclick"]',
        '*[id*="div-gpt-ad"]',
        '*[class*="ad-container"]',
        '*[class*="ad-banner"]',
        '*[class*="banner-ad"]',
        '*[class*="taboola"]',
        '*[id*="taboola"]',
        '*[class*="outbrain"]',
        '*[id*="outbrain"]',
        '.advertisement',
        '.adsContainer',
        '.ad-unit',
        // El objetivo marcado por el tester SIEMPRE se conserva visible
        '[data-fitts-target] { display: revert !important; }'
    ].join(',') + '{ display: none !important; }';

    var existing = document.getElementById(styleId);
    if (!existing) {
        var st = document.createElement('style');
        st.id = styleId;
        st.type = 'text/css';
        st.textContent = css;
        (document.head || document.documentElement).appendChild(st);
    }

    var AD_DOMAIN_RE = /(doubleclick\.net|googleadservices\.com|googlesyndication\.com|amazon-adsystem\.com|taboola\.com|outbrain\.com|criteo\.com|adnxs\.com|casalemedia\.com|rubiconproject\.com|adcolony\.com|unity3d\.com|adroll\.com|liadm\.com|moatads\.com|adservice\.google\.com|googletagservices\.com|bidswitch\.net|openx\.net|smartadserver\.com)/i;

    function esAd(o) {
        if (!o) return false;
        var tag = (o.tagName || '').toLowerCase();
        if (tag === 'iframe' || tag === 'frame' || tag === 'object' || tag === 'embed') {
            var src = (o.getAttribute && (o.getAttribute('src') || '')) || (o.src || '') || '';
            var name = (o.getAttribute && o.getAttribute('name')) || '';
            if (AD_DOMAIN_RE.test(src + ' ' + name)) return true;
        }
        var cls = (o.getAttribute && o.getAttribute('class')) || '';
        var id = (o.getAttribute && o.getAttribute('id')) || '';
        var data = (o.getAttribute && o.getAttribute('data-google-query-id')) || '';
        return /(^|[\s_-])(ad|ads|advert|ad-slot|google-ad|sponsored|banner-ad|adsbygoogle)([\s_-]|$)/i.test(cls + ' ' + id) || !!data;
    }

    function ocultar(el) {
        el.setAttribute('data-fitts-hidden-ad', 'true');
        el.style.setProperty('display', 'none', 'important');
    }

    window.fittsHideAds = function() {
        // Objetivo protegido: no ocultarlo ni a él ni a sus ancestros
        var target = document.querySelector('[data-fitts-target]');

        var all = document.querySelectorAll(
            '[class*="advert"],[class*="ad-slot"],[class*="adsbygoogle"],' +
            '[class*="google-ad"],[class*="sponsored"],[class*="banner-ad"],' +
            '[class*="taboola"],[id*="taboola"],[class*="outbrain"],[id*="outbrain"],' +
            '[class*="popup"],[id*="popup"],[class*="modal"],[class*="lightbox"],' +
            '[class*="overlay"],[id*="overlay"],[class*="interstitial"],' +
            '[class*="cookie"],[id*="cookie"],[class*="consent"],[class*="gdpr"],' +
            '[class*="cc-banner"],[class*="cookieconsent"],.advertisement,.adsContainer,.ad-unit'
        );
        for (var i = 0; i < all.length; i++) {
            var el = all[i];
            if (el.getAttribute && el.getAttribute('data-fitts-hidden-ad')) continue;
            // Proteger el objetivo Y TODOS SUS ANCESTROS: un overlay/banner no
            // puede esconderse si el objetivo vive dentro de él.
            if (target && (el === target || target.contains(el) || el.contains(target))) continue;
            ocultar(el);
        }

        var frames = document.querySelectorAll('iframe, frame, object, embed');
        for (var j = 0; j < frames.length; j++) {
            var f = frames[j];
            if (f.getAttribute && f.getAttribute('data-fitts-hidden-ad')) continue;
            if (target && (f === target || target.contains(f) || f.contains(target))) continue;
            if (esAd(f)) ocultar(f);
        }
    };

    // Atrapar anuncios que llegan después de cargar (SPA, lazyload, rotación)
    var timer = null;
    var obs = new MutationObserver(function() {
        if (timer) clearTimeout(timer);
        timer = setTimeout(function() {
            timer = null;
            window.fittsHideAds();
        }, 120);
    });
    try {
        obs.observe(document.documentElement || document,
                    { childList: true, subtree: true });
    } catch (e) {}

    window.fittsHideAds();
})();
"""

