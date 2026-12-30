"""Keyboard and screen-reader behaviour (the rest needs a human or axe)."""

import pytest

pytestmark = pytest.mark.browser

STATUS = "document.querySelector('[role=status]').textContent"


@pytest.mark.parametrize("key", ["Enter", "Space"])
@pytest.mark.parametrize("icon", [".marker-cluster", ".mm-emoji-pin"])
def test_map_markers_work_from_the_keyboard(page, base_url, icon, key):
    """Leaflet makes markers focusable buttons, but Enter/Space did nothing."""
    page.goto(f"{base_url}/map.html")
    page.wait_for_selector(".marker-cluster", state="attached")
    if icon == ".mm-emoji-pin":
        # The fixture's points all share clusters: leave one to stand alone
        # (once the opening zoom has finished, or it would undo setView)
        page.wait_for_timeout(600)
        page.evaluate(
            "() => { const [keep, ...rest] = window.mmPinClusters.getLayers();"
            " window.mmPinClusters.removeLayers(rest);"
            " window.mmPinMap.setView(keep.getLatLng(), 5, {animate: false}); }")
    marker = page.locator(f"#pinMap {icon}").first
    marker.wait_for(state="attached", timeout=5000)
    marker.evaluate("e => e.focus()")
    page.keyboard.press(key)
    page.wait_for_selector("#mapTitle:not([hidden])", timeout=3000)
    assert page.locator("#mapGrid a").count() > 0
    assert page.evaluate("document.activeElement.id") == "mapTitle"


def test_map_markers_have_names(page, base_url):
    page.goto(f"{base_url}/map.html")
    page.wait_for_selector(".leaflet-marker-icon", state="attached")
    icons = page.evaluate(
        "[...document.querySelectorAll('.leaflet-marker-icon')]"
        ".map(e => [e.getAttribute('aria-label'), e.textContent.trim()])")
    for name, drawn in icons:
        assert name and "🔵" not in name
        if drawn.isdigit():
            # The name must contain the visible number, for voice control
            assert name.startswith(drawn + " item"), (name, drawn)


@pytest.mark.parametrize("path, build, data", [
    ("posts.html", "mmPostsGridTile", "postData"),
    ("stories.html", "mmStoriesGridTile", "storiesData"),
    ("flickr.html", "mmFlickrGridTile", "flickrData"),
])
def test_server_and_client_describe_images_alike(page, base_url, path, build, data):
    """_alt_text() in generator.py and mmAltText() in a11y.js must agree."""
    html = page.request.get(f"{base_url}/{path}").text()
    page.goto(f"{base_url}/{path}")
    pairs = page.evaluate(
        """([html, build, data]) =>
            [...new DOMParser().parseFromString(html, 'text/html')
                .querySelectorAll('.grid-item, .story-item')].map(tile => {
                const key = tile.dataset.id || tile.dataset.timestamp;
                return [tile.querySelector('img').alt,
                        window[build](key, window[data][key]).querySelector('img').alt];
            })""", [html, build, data])
    assert pairs
    assert all(server == client for server, client in pairs), pairs


def test_only_the_current_slide_is_exposed(page, base_url):
    page.goto(f"{base_url}/posts.html")
    index = page.evaluate(
        "(Object.values(window.postData).find(p => p.m.length > 1) || {}).i")
    if index is None:
        pytest.skip("no carousel in the fixture")
    page.evaluate("i => window.mmOpenPost(i)", index)
    page.locator(".slideshow-dot").nth(1).click()
    page.wait_for_timeout(400)      # the cross-fade
    # Look at the photos themselves: a visible slide can hold a hidden one
    shown = page.evaluate(
        "[...document.querySelectorAll('#postMedia .media-slide > *')]"
        ".map(e => e.checkVisibility({visibilityProperty: true, opacityProperty: true}))")
    assert shown.count(True) == 1 and shown[1]
    dot = page.locator('.slideshow-dot[aria-current="true"]')
    assert dot.get_attribute("aria-label") == "Go to photo 2"
    box = dot.bounding_box()
    assert box["width"] >= 24 and box["height"] >= 24


def test_a_scrolling_caption_is_a_tab_stop(page, base_url):
    """Safari doesn't make a scrolling block focusable by itself."""
    page.goto(f"{base_url}/posts.html")
    page.evaluate("Object.values(window.postData).forEach((p, n) => {"
                  " p.tt = n ? 'Short' : 'A long caption. '.repeat(400); })")
    short, long = page.evaluate(
        "Object.values(window.postData).slice(0, 2).map(p => p.i).reverse()")
    page.evaluate("i => window.mmOpenPost(i)", long)
    page.wait_for_selector('#postCaption[tabindex="0"]', timeout=3000)
    page.evaluate("i => window.mmOpenPost(i)", short)
    page.wait_for_selector("#postCaption:not([tabindex])", timeout=3000)


def test_tag_changes_are_announced(page, base_url):
    page.goto(f"{base_url}/tags.html")
    page.locator("#tagFilter").fill("holiday")
    page.wait_for_function(f"{STATUS} === '1 tag'", timeout=3000)
    page.locator(".city-chip:visible").first.click()
    assert page.evaluate(STATUS).startswith("Showing holiday")


def test_skip_link_jumps_the_tags_and_keeps_the_hash(page, base_url):
    page.goto(f"{base_url}/tags.html#tag=holiday")
    page.locator("#tagSkip").focus()
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "tagTitle"
    assert page.url.endswith("#tag=holiday")


def test_clicking_the_map_centres_it(page, base_url):
    """Panning must not depend on dragging (WCAG 2.5.7)."""
    page.goto(f"{base_url}/map.html")
    page.wait_for_selector(".marker-cluster", state="attached")
    page.wait_for_timeout(600)      # the opening zoom
    page.evaluate("window.mmPinMap.setView([0, 60], 6, {animate: false})")
    page.locator("#pinMap").scroll_into_view_if_needed()
    x, y, lat, lng = page.evaluate(
        "() => { const m = window.mmPinMap, r = m.getContainer().getBoundingClientRect();"
        " const x = r.x + r.width / 2 + 100, y = Math.max(r.y, 0) + 60;"
        " const p = m.mouseEventToLatLng({clientX: x, clientY: y});"
        " return [x, y, p.lat, p.lng]; }")
    page.mouse.click(x, y)
    page.wait_for_timeout(1000)     # double-click grace, then the pan
    centre = page.evaluate("[mmPinMap.getCenter().lat, mmPinMap.getCenter().lng]")
    assert centre == pytest.approx([lat, lng], abs=0.1)


@pytest.mark.parametrize("path, tile, close, forward, dialog", [
    ("posts.html", ".grid-item", "closeModal", "modalNext", "#postModal"),
    ("flickr.html", ".flickr-tile", "closeFlickr", "flickrNext", "#flickrModal"),
    ("stories.html", ".story-item", "storyClose", "storyNext", "#storyViewer"),
])
def test_next_keeps_focus_and_says_what_is_shown(page, base_url, path, tile,
                                                 close, forward, dialog):
    """Focus jumped to Close on every step, so a second Enter shut the viewer."""
    page.goto(f"{base_url}/{path}")
    page.locator(tile).first.click()
    page.wait_for_function(f"document.activeElement.id === '{close}'")
    status = page.locator(f"{dialog} [role=status]")
    assert status.text_content() == ""
    page.locator(f"#{forward}").focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(700)
    assert page.evaluate("document.activeElement.id") == forward
    assert status.text_content()


def test_city_pins_are_named_and_never_overlap(page, base_url):
    page.goto(f"{base_url}/cities.html")
    page.wait_for_selector("#cityMap .leaflet-marker-icon", state="attached")
    page.wait_for_timeout(500)
    icons = page.evaluate(
        "[...document.querySelectorAll('#cityMap .leaflet-marker-icon')].map(e => {"
        " const r = e.getBoundingClientRect();"
        " return [e.getAttribute('aria-label'), r.x, r.y, r.width, r.height]; })")
    for i, (name, x, y, w, h) in enumerate(icons):
        assert name and "🔵" not in name
        assert w >= 24 and h >= 24
        for _, x2, y2, w2, h2 in icons[i + 1:]:
            assert x + w <= x2 or x2 + w2 <= x or y + h <= y2 or y2 + h2 <= y


@pytest.mark.parametrize("key", ["Enter", "Space"])
def test_city_pin_opens_from_the_keyboard(page, base_url, key):
    page.goto(f"{base_url}/cities.html")
    page.wait_for_selector("#cityMap .leaflet-marker-icon", state="attached")
    page.wait_for_timeout(500)
    for _ in range(8):     # groups zoom in until a single city has focus
        icon = page.locator("#cityMap .leaflet-marker-icon").first
        single = "mm-emoji-pin" in icon.get_attribute("class")
        icon.focus()
        page.keyboard.press(key)
        page.wait_for_timeout(800)
        if single:
            break
        assert page.evaluate(
            "document.activeElement.classList.contains('leaflet-marker-icon')")
    assert page.evaluate("document.activeElement.className") == "popup-view-link"
