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

    // Tell screen readers about a change that doesn't move focus. While a
    // dialog is open they may ignore the rest of the page, so a viewer passes
    // itself as `within`. A region has to exist before its text changes: the
    // page's is made on load, and a viewer makes its own by announcing '' as
    // it opens.
    function statusRegion(within) {
        if (!within.mmStatus) {
            var el = document.createElement('div');
            el.className = 'visually-hidden';
            el.setAttribute('role', 'status');
            within.appendChild(el);
            within.mmStatus = el;
        }
        return within.mmStatus;
    }
    window.mmAnnounce = function (text, within) {
        statusRegion(within || document.body).textContent = text;
    };
    document.addEventListener('DOMContentLoaded', function () {
        statusRegion(document.body);
    });

    // Where focus goes when a viewer shows an item: to Close as it opens, but
    // moving on leaves it alone, so Next can be pressed again. (A control that
    // was rebuilt with the item takes focus down with it: Close then too.)
    window.mmViewerFocus = function (dialog, closeButton, opening) {
        if (opening || !dialog.contains(document.activeElement)) closeButton.focus();
    };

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

    // Leaflet's only name for a divIcon marker is its text (a number, or 🔵).
    // This gives a marker class whose icon is labelled as it is drawn, so only
    // for markers actually on screen.
    window.mmLabelled = function (Base, nameOf) {
        return Base.extend({
            _initIcon: function () {
                Base.prototype._initIcon.call(this);
                if (this._icon) this._icon.setAttribute('aria-label', nameOf(this));
            },
        });
    };

    // A keydown handler that treats Enter and Space on a marker as a click,
    // which Leaflet leaves to us.
    window.mmOnActivate = function (handler) {
        return function (e) {
            var key = e.originalEvent.key;
            if (key !== 'Enter' && key !== ' ') return;
            e.originalEvent.preventDefault();   // Space would scroll the page
            handler(e.layer);
        };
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
