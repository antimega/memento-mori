// Small accessibility helpers shared by the grids, the viewers and the maps.
// Load it before every other script that uses them. It touches no DOM until
// one of the helpers is called.
(function () {
    var ALT_MAX = 150;

    // Text alternative for an item's image: its caption on one line, cut to a
    // sensible length, or "<kind>, <date>" when it has none.
    // Parity target: _alt_text() in generator.py — change both together.
    window.mmAltText = function (text, kind, date) {
        var chars = Array.from((text || '').replace(/\s+/g, ' ').trim());
        if (!chars.length) return date ? kind + ', ' + date : kind;
        if (chars.length <= ALT_MAX) return chars.join('');
        return chars.slice(0, ALT_MAX - 1).join('').trim() + '…';
    };

    // Tell screen readers about a change that doesn't move focus. The region
    // has to be in the page before its text changes, so it is made on load.
    var status = null;
    function statusRegion() {
        if (!status) {
            status = document.createElement('div');
            status.className = 'visually-hidden';
            status.setAttribute('role', 'status');
            document.body.appendChild(status);
        }
        return status;
    }
    window.mmAnnounce = function (text) {
        statusRegion().textContent = text;
    };
    document.addEventListener('DOMContentLoaded', statusRegion);

    // Make a scrolling block a tab stop, but only while it has something to
    // scroll. Chromium does this by itself; Safari doesn't, which leaves the
    // rest of a long caption out of reach of the keyboard.
    window.mmScrollFocus = function (el, label) {
        if (!el) return;
        function update() {
            if (el.scrollHeight > el.clientHeight + 1) {
                el.setAttribute('tabindex', '0');
                el.setAttribute('role', 'region');
                el.setAttribute('aria-label', label);
            } else {
                el.removeAttribute('tabindex');
                el.removeAttribute('role');
                el.removeAttribute('aria-label');
            }
        }
        if (!el.mmScrollObserver && 'ResizeObserver' in window) {
            el.mmScrollObserver = new ResizeObserver(update);
            el.mmScrollObserver.observe(el);
        }
        update();
    };

    // Clicking an empty part of a map centres it there, so panning doesn't
    // depend on dragging. It waits a moment, because the first click of a
    // double-click (zoom) must not move the map.
    window.mmClickToPan = function (map) {
        var timer = null;
        var pressed = null;
        // Where the press began, not where the click ended: the first press
        // focuses the map, and Safari then scrolls the page under the pointer.
        map.on('mousedown', function (e) { pressed = e.latlng; });
        map.on('click', function (e) {
            var target = pressed || e.latlng;
            clearTimeout(timer);
            timer = setTimeout(function () {
                var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
                // Not panTo: setView stops at the map's maxBounds instead of
                // sliding past them and back.
                map.setView(target, map.getZoom(), { animate: !reduce });
            }, 300);
        });
        map.on('dblclick zoomstart dragstart', function () { clearTimeout(timer); });
    };
})();
