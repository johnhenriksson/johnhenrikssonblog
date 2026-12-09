"""Visual check of a blog page: distorted images and horizontal overflow at desktop and phone width.

Usage: python check_images.py <base-url> <path> <out-dir>
  e.g. python check_images.py http://localhost:8765 /blog/2026/my-post/ /tmp/scratch
Saves top-of-page screenshots as <out-dir>/page-1280.png and page-390.png.
Exits 1 if any image is distorted or the page scrolls sideways.
"""
import sys
from playwright.sync_api import sync_playwright

base, path, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
failed = False
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (1280, 390):
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.goto(base + path, wait_until="networkidle")
        page.screenshot(path=f"{outdir}/page-{width}.png")
        # Lazy-loaded images only load when scrolled into view.
        for img in page.query_selector_all(".gblog-markdown img"):
            img.scroll_into_view_if_needed()
        page.wait_for_timeout(800)
        result = page.evaluate("""() => {
            const imgs = [...document.querySelectorAll('.gblog-markdown img')];
            const distorted = imgs.filter(i => i.naturalWidth).map(i => {
                const r = i.getBoundingClientRect();
                return {src: i.currentSrc.split('/').pop(), natural: i.naturalWidth / i.naturalHeight, rendered: r.width / r.height};
            }).filter(x => Math.abs(x.natural - x.rendered) / x.natural > 0.02);
            const notLoaded = imgs.filter(i => !i.naturalWidth).map(i => i.getAttribute('src'));
            return {count: imgs.length, distorted, notLoaded, scrollWidth: document.documentElement.scrollWidth};
        }""")
        overflow = result["scrollWidth"] > width
        print(f"{width}px: {result['count']} images, distorted: {len(result['distorted'])}, "
              f"not loaded: {len(result['notLoaded'])}, horizontal overflow: {overflow}")
        for d in result["distorted"]:
            print(f"  distorted {d['src']}: natural {d['natural']:.2f} vs rendered {d['rendered']:.2f}")
        for s in result["notLoaded"]:
            print(f"  not loaded: {s}")
        failed |= bool(result["distorted"] or result["notLoaded"] or overflow)
        page.close()
    browser.close()
sys.exit(1 if failed else 0)
