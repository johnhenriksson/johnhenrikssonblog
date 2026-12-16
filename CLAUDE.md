# CLAUDE.md

Personal tech blog of John Henriksson, branded **iopswizard** (same name as his YouTube channel), published at https://iopswizard.com/. It moved from https://johnhenriksson.se/ in December 2026. The old domain 301-redirects every path to the new one (see Domains below).
Topics: NetApp ONTAP, VMware/vSphere, Veeam, Proxmox, Terraform/Packer/Ansible, Kubernetes, homelab.

## Stack

- **Hugo** static site generator, built on Netlify with Hugo `0.171.0` (pinned in `netlify.toml`).
- **Theme:** [hugo-geekblog](https://github.com/thegeeklab/hugo-geekblog) `v6.0.1` (requires Hugo >= 0.160).
  - The theme is **not** in git. `make doc` / `make doc-assets` downloads the release tarball into `themes/` (git-ignored), pinned by `THEME_VERSION` in the `Makefile`.
- **Hosting/CI:** GitHub (`git@github.com:johnhenriksson/johnhenrikssonblog.git`) → Netlify. Pushing to `main` deploys to production. The Netlify site is still named `johnhenriksson`, so preview URLs keep that name. All contexts build with `hugo --gc --minify` (previews also `--buildFuture`).
- Extras: Google Analytics (`[services.googleAnalytics]` in `hugo.toml`, injected via `layouts/partials/head/custom.html`), Disqus comments (`services.disqus`), Atom feed at `/feed.xml`.

## Commands

```bash
make doc          # download theme + build into ./public (what Netlify runs)
make doc-assets   # only download/refresh the theme
hugo server -D    # local preview incl. drafts at http://localhost:1313
hugo --gc --minify
make clean        # removes themes/ and public/
```

Run `make doc-assets` once before `hugo server` so the theme exists locally. Use the same Hugo version as `netlify.toml`; a build should produce no `WARN deprecated` lines.

Hugo is not installed on this machine. Download the pinned version into the scratchpad instead of installing it system-wide:

```bash
curl -sSL https://github.com/gohugoio/hugo/releases/download/v0.171.0/hugo_extended_0.171.0_linux-amd64.tar.gz | tar -xz -C <scratch>/ hugo
<scratch>/hugo --gc -d <scratch>/out --cacheDir <scratch>/cache   # keep build output out of the repo
```

The first build takes ~40 s because every image is resized. Netlify has no Hugo cache, so every Netlify build pays this cost.

## Repository layout

- `hugo.toml` – site config (baseURL, `locale`, theme, `[params]` incl. home title/description and SEO settings, author cascade for `/blog/`, related-posts config, taxonomy `tags` only (no `authors` taxonomy), Atom output, goldmark `unsafe = true`, class-based syntax highlighting).
- `netlify.toml` – build command, Hugo version, per-context build commands, and `[[redirects]]`: a **fallback** for the domain move (every `http(s)://(www.)johnhenriksson.se/*` → `https://iopswizard.com/:splat`, 301, `force = true`; in normal operation Cloudflare does these redirects, see Domains), then `/authors/*` → `/about/`. Old-domain author URLs have their own rules first so they redirect once, not twice. Put future URL moves here too, and avoid redirect chains.
- `content/blog/<YYYY>/<slug>/index.md` – posts as **page bundles**; images live next to `index.md` (sometimes in an `img/` subfolder).
- `content/about/index.md` – About page (`type: page`). It starts with `{{< profile >}}` (photo, title and the profile links from the author data). The "Connect with Me" paragraph names the same accounts in prose; update it too when an account is added or removed. To change the photo or profile links, edit `data/authors/john.yaml`, not the page.
- `data/menu/extra.yml` – header menu (Blog, About).
- `data/authors/john.yaml` – author profile (`name`, `url: /about/`, `title`, `photo`, and `links`: a list of `name`/`url` pairs in display order: YouTube, LinkedIn, GitHub, then the iopswizard accounts connected in Postiz: Instagram, Facebook, Mastodon (mastodon.social) and Bluesky). It feeds the byline, the `{{< profile >}}` card on the About page (`layouts/shortcodes/profile.html`), the `rel="me"` links and the About page's schema.org `ProfilePage` (`layouts/partials/head/rel-me.html`). The photo is `assets/images/john-henriksson.jpg`; it's in `assets/` rather than the page bundle so only a resized 400×400 WebP (no EXIF) is published. `geekblogAuthor = 'john'`, and every post gets `authors: [john]` via cascade. There is **no authors taxonomy**: a single-author list page only duplicated `/blog/`. Old `/authors/*` URLs 301-redirect to `/about/` (`netlify.toml`).
- `layouts/_default/single.html` – overrides the theme's single page (based on theme v6.0.1): no feature-image banner, Disqus, "Related posts" (by shared tags), and a build error if a post has no `description`.
- `layouts/_default/baseof.html` – theme copy (v6.0.1); only change is the home `<title>` from `params.homeTitle`.
- `layouts/partials/metadata.html` – theme copy (v6.0.1); only change is that the author byline links to the author's `url` (About) instead of an authors list page.
- `layouts/_default/_markup/render-link.html` – Markdown link hook (theme copy + change): `http(s)` links to other hosts get `target="_blank" rel="noopener"`. Internal links, `#anchors` and `mailto:` stay as they are. A small script in `layouts/partials/head/custom.html` does the same for external links in theme templates (e.g. the footer). Keep internal links in the same tab.
- `layouts/_default/_markup/render-image.html` – Markdown image hook: resizes bundle PNG/JPG to WebP (800w/1600w), adds width/height and lazy loading, links to the original; **build fails on missing alt text**. Relies on `.gblog-markdown img { height: auto; }` in `static/custom.css`. The theme only sets `max-width: 100%`, so without that rule the width/height attributes squash every image.
- `layouts/partials/utils/featured.html` + `utils/og-card.html` – `og:image`: feature/cover image if present, else a generated 1200×630 card with the title, the logo (`assets/images/avatar.png`) and the site's host name taken from `baseURL` (`assets/og/base.png` + Liberation Sans fonts in `assets/og/`).
- `layouts/robots.txt` – served because `enableRobotsTXT = true`; points to the sitemap.
- `layouts/partials/head/` – custom head (GA, external-link script, Disqus reload when the color toggle changes), `rel-me.html` and favicons.
- `static/` – `custom.css` (theme color overrides, brand color `#16537e`, the `height: auto` rule for post images, the `.profile-card` styles, and `#disqus_thread iframe { color-scheme: light; }` which keeps Disqus readable in dark mode), `syntax.css`, `brand.png` (header logo, set by `params.logo`) and `favicon/`. The logo and every favicon are generated from `assets/images/avatar.png` (the iopswizard hat, 400×400). To change the logo, replace that file and regenerate them with Pillow: 128 px `brand.png`, 16/32 px PNGs, `favicon.ico` (16/32/48), 180 px `apple-touch-icon.png` on white, 192/512 px android icons, and the 150 px mstile. The paths in `site.webmanifest` and `browserconfig.xml` include `/favicon/`.
- `public/`, `resources/_gen/`, `themes/` – build output, Hugo cache and downloaded theme; all git-ignored.

## Writing a new post

1. Create `content/blog/<current year>/<kebab-case-slug>/index.md`.
2. `hugo new content/blog/<year>/<slug>/index.md` creates it from `archetypes/default.md`. Front matter is YAML:
   ```yaml
   ---
   title: 'Post Title'
   date: 2026-01-15
   description: '120-160 chars, what the reader can do + product names/versions'   # required
   tags: [netapp, ontap]   # 2-4 tags from the list below
   draft: true     # remove when ready to publish
   ---
   ```
3. Put screenshots in the bundle folder. To use the theme `img` shortcode, declare them as resources:
   ```yaml
   resources:
     - name: export_policy
       src: image-2.png
   ```
   and reference with `{{< img name="export_policy" size="small" alt="Export Policy" >}}` (`size` optional).
   Plain markdown images (`![descriptive alt text](image.png)`) are preferred: they are resized automatically. Alt text is required.
4. Links: plain Markdown `[text](url)`. External links open in a new tab automatically, so don't add `target` or raw `<a>` HTML. Use site-relative paths (`/blog/2024/ontap-hardening/`) for internal links.
5. YouTube: `{{< youtube VIDEO_ID >}}`.
6. Mermaid and other theme shortcodes are available (raw HTML is allowed in markdown).
7. Style: practical, first-person how-to posts in English — state tested versions (e.g. "tested with ONTAP 9.17.1 and Veeam v12.3.2"), short intro, numbered steps, `##` sections, code blocks with a language tag.

## SEO rules (enforced or expected for every post)

- **`description` is required** (build fails without it on non-draft posts). 120–160 characters, lead with the task and product (e.g. "Set up an immutable Veeam repository on NetApp ONTAP S3 with Object Lock. Tested with ONTAP 9.17.1 and Veeam 12.3.2."). Don't start with "In this post…".
- **Alt text is required** on every Markdown image (build fails otherwise). Describe what the screenshot shows.
- **Title** names the product and, for how-tos, the version (e.g. "Build Ubuntu 24.04 VM on vSphere with Packer").
- **Tags:** 2–4 from the fixed set: `netapp`, `ontap`, `trident`, `vmware`, `vsphere`, `vcloud-director`, `veeam`, `proxmox`, `kubernetes`, `prometheus`, `terraform`, `packer`, `ansible`, `powershell`, `security`, `networking`, `homelab`, `certification`, `community`. Tags drive the related-posts list and indexed tag pages (`/tags/<tag>/`). Add a new tag only when several posts will share it.
- **Link** to earlier related posts in the text. When a post supersedes an older one, add a `{{< hint type=note title="Updated version available" >}}` at the top of the old post (see the 2020 Packer post).
- Keep source images reasonable (screenshots as PNG, photos as JPG under ~2 MB); the build resizes them, but the originals stay in git.
- After adding posts, the sitemap (`/sitemap.xml`) and `robots.txt` update automatically; Google Search Console/Bing Webmaster Tools are managed by John.

## Reviewing a post John has added

New posts are often drafted elsewhere (e.g. for LinkedIn) and dropped in without Hugo conventions. The `review-post` skill (`.claude/skills/review-post/`) is the step-by-step procedure: find, check, fix, build, check visually, PR, merge, verify live. It has two helper scripts: `check_images.py` and `check_live.sh`. Check for:

- **Wrong file name.** The post must be `index.md`. A draft saved as `article.md` (or any other name) is published as a separate page at `<slug>/article/` instead of the post, and its `img/` paths no longer resolve. Rename it with plain `mv` (the file is untracked).
- **Extra markdown files.** Only `index.md` is published. A second `.md` in the post folder (e.g. a `commands.md` cheat sheet) is never rendered, so a link to it is dead. Fold it into the post as a section (as in the ARP guide's cheat sheet) and/or link the copy in the companion repo. Don't commit the leftover file.
- **Missing front matter.** A `# Title` heading on line 1 with no `---` block fails the build (no description) and has no date. Move the title into front matter (aim for ~60 characters) and delete the H1, because the theme renders the title.
- **LinkedIn leftovers:** a trailing `#Hashtag` line (remove it; use `tags`), "see my LinkedIn post(s)" with no link (ask John for the URL, or drop the line if he says so), bare bold URLs (use descriptive link text).
- **Alt text and captions.** Open each screenshot and describe what it actually shows. Don't guess from the surrounding text. Also check that the caption and the paragraph around each image match the screenshot. Drafts sometimes reuse a screenshot for the wrong step: in the MAV post, the "ransomware protection" image actually showed the vetoed snapshot card. Check details shown in screenshots, such as request numbers, snapshot names and rule levels, against the text.
- **Code blocks** without a language: use `text` for the ONTAP CLI and other device CLIs, and `bash`, `xml`, `yaml` and so on where they fit.
- **Tables** with an empty header row (`| | |`): give the columns real headers. Otherwise the table renders with a blank header row.
- **Links to the companion GitHub repo:** check that the files the post names exist (`gh api repos/johnhenriksson/<repo>/contents/<path>`) and that names, IDs and env vars match the code. For example, compare the post's env vars with `*.env.example`, rule IDs and levels with the Wazuh rule XML, and install paths with the systemd unit.
- Internal links to related earlier posts. American spelling. The ONTAP security posts form a series: [hardening](/blog/2024/ontap-hardening/) → [ransomware alerts to SOC](/blog/2026/ontap-soc-integration/) (Wazuh + Mattermost) → [multi-admin verification](/blog/2026/ontap-mav-integration/) (AD, GLPI, Mattermost, Wazuh) → [ARP step by step](/blog/2026/ontap-arp-guide/) (set up, test, recover, tune). New posts in that area should link back to them, and the earlier posts should get a link forward where it fits.
- **Date:** use the day it's added. Production builds without `--buildFuture`, so a future date hides the post until that day.

To keep a post out of the repo/site without deleting it locally, it can be listed in `.gitignore` under "unwanted blog posts" (as done for the Proxmox NFS post), or set `draft: true`.

## Conventions & gotchas

- **Domains:** `iopswizard.com` (apex) is the primary domain in Netlify, and `www.iopswizard.com` redirects to it. DNS for `iopswizard.com` is in Cloudflare with **DNS-only (grey cloud)** records pointing at Netlify: no Cloudflare proxy, because Netlify issues the certificate and serves the CDN.
  - **Old domain `johnhenriksson.se`:** the redirects to the new domain are done by **Cloudflare**. Its `@` and `www` records are **proxied (orange cloud)**. The SSL/TLS mode is Full (strict), and Always Use HTTPS is off. Two **Redirect Rules**, in this order, send every `http`/`https`/`www` URL to iopswizard.com in **one hop**:
    1. `(http.host in {"johnhenriksson.se" "www.johnhenriksson.se"} and starts_with(http.request.uri.path, "/authors/"))` → static `https://iopswizard.com/about/`, 301.
    2. `(http.host in {"johnhenriksson.se" "www.johnhenriksson.se"})` → dynamic `concat("https://iopswizard.com", http.request.uri.path)`, 301, query string preserved.

    Write the expressions with `http.host in {…}`, not `or`/`and` chains: `and` binds tighter than `or`, and a mis-grouped rule once sent every old URL to `/about/`. After any change to them, check all old sitemap URLs (http apex and https www) for exactly one hop to the matching new URL.
  - **Netlify side:** `johnhenriksson.se` and `www.johnhenriksson.se` are still domain aliases with a certificate, and the matching rules in `netlify.toml` are only a fallback in case the Cloudflare proxy is turned off. Changing the primary domain dropped `www.johnhenriksson.se` from Netlify, and it had to be re-added as an alias.
  - **Email:** `johnhenriksson.se` also has John's email (MXroute MX/SPF records, not proxied). Keep its DNS, its renewal and the redirects for good.
  - **Done in December 2026:** Search Console Change of Address, Bing Webmaster Tools Site Move, and the Disqus domain migration. Google Analytics uses the same property (`G-577F6CRZMN`), and its Search Console link now points to the iopswizard.com property. A web stream can be linked to only one Search Console property, so the old johnhenriksson.se link had to be removed first. The Disqus shortname is still `johnhenriksson-se`.
  - Keep the johnhenriksson.se properties in Search Console and Bing at least until the move is processed; old search data stays there.

- Commit messages are short and informal; commit/push only when asked — pushing to `main` publishes the site.
- The working copy is synced from macOS and picks up AppleDouble `._*` files and `.DS_Store`; both are git-ignored. Never force-add them.
- `disablePathToLower = true`: URL paths keep the folder name's case — keep slugs lowercase kebab-case.
- When bumping Hugo, update `HUGO_VERSION` in `netlify.toml` (check the theme's `min_version`). When bumping the theme, update `THEME_VERSION` in `Makefile`, diff the theme's `baseof.html`, `single.html`, `partials/metadata.html`, `_markup/render-link.html` and `partials/utils/featured.html` against the overrides in `layouts/`, and check the variables in `static/custom.css` still exist.
- **Workflow:** every change goes on a branch with a PR. Netlify builds a deploy preview at `https://deploy-preview-<PR#>--johnhenriksson.netlify.app`. Merge only when John asks (merging deploys to production), then check the live site.
- Deploy previews and branch deploys run `make doc-assets && hugo …` (`netlify.toml`); production runs `make doc`. Any new build context must fetch the theme first, because it is not in git.
- **CSS specificity:** the theme styles every image inside posts with `.gblog-markdown img` (border-radius, sizing). Custom selectors for elements in content must beat it: prefix them with `.gblog-markdown`, e.g. `.gblog-markdown .profile-card__photo`.
- **Look at the rendered pages before calling a layout, template or CSS change done.** HTML/curl checks miss visual bugs (that is how squashed images reached production once). Use Playwright from a scratchpad venv (`python3 -m venv` lacks ensurepip here):
  ```bash
  uv venv <scratch>/pw && uv pip install -p <scratch>/pw/bin/python playwright && <scratch>/pw/bin/playwright install chromium
  ```
  Screenshot the affected pages at 1280 px and 390 px wide. For images, compare `naturalWidth/naturalHeight` with the rendered box ratio. Test against a local build (`python3 -m http.server` in the output dir) or the deploy preview.
