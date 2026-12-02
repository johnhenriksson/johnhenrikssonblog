# CLAUDE.md

Personal tech blog of John Henriksson, published at https://johnhenriksson.se/.
Topics: NetApp ONTAP, VMware/vSphere, Veeam, Proxmox, Terraform/Packer/Ansible, Kubernetes, homelab.

## Stack

- **Hugo** static site generator, built on Netlify with Hugo `0.171.0` (pinned in `netlify.toml`).
- **Theme:** [hugo-geekblog](https://github.com/thegeeklab/hugo-geekblog) `v6.0.1` (requires Hugo >= 0.160).
  - The theme is **not** in git. `make doc` / `make doc-assets` downloads the release tarball into `themes/` (git-ignored), pinned by `THEME_VERSION` in the `Makefile`.
- **Hosting/CI:** GitHub (`git@github.com:johnhenriksson/johnhenrikssonblog.git`) → Netlify. Pushing to `main` deploys to production. All contexts build with `hugo --gc --minify` (previews also `--buildFuture`).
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

## Repository layout

- `hugo.toml` – site config (baseURL, `locale`, theme, `[params]` incl. home title/description and SEO settings, author cascade for `/blog/`, related-posts config, taxonomies `tags`/`authors`, Atom output, goldmark `unsafe = true`, class-based syntax highlighting).
- `netlify.toml` – build command, Hugo version and per-context build commands.
- `content/blog/<YYYY>/<slug>/index.md` – posts as **page bundles**; images live next to `index.md` (sometimes in an `img/` subfolder).
- `content/about/index.md` – About page (`type: page`).
- `data/menu/extra.yml` – header menu (Blog, About).
- `data/authors/john.yaml` – author profile (`geekblogAuthor = 'john'`; every post gets `authors: [john]` via cascade).
- `layouts/_default/single.html` – overrides the theme's single page (based on theme v6.0.1): no feature-image banner, Disqus, "Related posts" (by shared tags), and a build error if a post has no `description`.
- `layouts/_default/baseof.html` – theme copy (v6.0.1); only change is the home `<title>` from `params.homeTitle`.
- `layouts/_default/_markup/render-image.html` – Markdown image hook: resizes bundle PNG/JPG to WebP (800w/1600w), adds width/height and lazy loading, links to the original; **build fails on missing alt text**.
- `layouts/partials/utils/featured.html` + `utils/og-card.html` – `og:image`: feature/cover image if present, else a generated 1200×630 card with the title (`assets/og/base.png` + Liberation Sans fonts in `assets/og/`).
- `layouts/robots.txt` – served because `enableRobotsTXT = true`; points to the sitemap.
- `layouts/partials/head/` – custom head (GA) and favicons.
- `static/` – `custom.css` (theme color overrides, brand color `#16537e`), `syntax.css`, `brand.svg`, `favicon/`.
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
4. YouTube: `{{< youtube VIDEO_ID >}}`.
5. Mermaid and other theme shortcodes are available (raw HTML is allowed in markdown).
6. Style: practical, first-person how-to posts in English — state tested versions (e.g. "tested with ONTAP 9.17.1 and Veeam v12.3.2"), short intro, numbered steps, `##` sections, code blocks with a language tag.

## SEO rules (enforced or expected for every post)

- **`description` is required** (build fails without it on non-draft posts). 120–160 characters, lead with the task and product (e.g. "Set up an immutable Veeam repository on NetApp ONTAP S3 with Object Lock. Tested with ONTAP 9.17.1 and Veeam 12.3.2."). Don't start with "In this post…".
- **Alt text is required** on every Markdown image (build fails otherwise). Describe what the screenshot shows.
- **Title** names the product and, for how-tos, the version (e.g. "Build Ubuntu 24.04 VM on vSphere with Packer").
- **Tags:** 2–4 from the fixed set: `netapp`, `ontap`, `trident`, `vmware`, `vsphere`, `vcloud-director`, `veeam`, `proxmox`, `kubernetes`, `prometheus`, `terraform`, `packer`, `ansible`, `powershell`, `security`, `networking`, `homelab`, `certification`, `community`. Tags drive the related-posts list and indexed tag pages (`/tags/<tag>/`). Add a new tag only when several posts will share it.
- **Link** to earlier related posts in the text. When a post supersedes an older one, add a `{{< hint type=note title="Updated version available" >}}` at the top of the old post (see the 2020 Packer post).
- Keep source images reasonable (screenshots as PNG, photos as JPG under ~2 MB); the build resizes them, but the originals stay in git.
- After adding posts, the sitemap (`/sitemap.xml`) and `robots.txt` update automatically; Google Search Console/Bing Webmaster Tools are managed by John.

To keep a post out of the repo/site without deleting it locally, it can be listed in `.gitignore` under "unwanted blog posts" (as done for the Proxmox NFS post), or set `draft: true`.

## Conventions & gotchas

- Commit messages are short and informal; commit/push only when asked — pushing to `main` publishes the site.
- The working copy is synced from macOS and picks up AppleDouble `._*` files and `.DS_Store`; both are git-ignored. Never force-add them.
- `disablePathToLower = true`: URL paths keep the folder name's case — keep slugs lowercase kebab-case.
- When bumping Hugo, update `HUGO_VERSION` in `netlify.toml` (check the theme's `min_version`). When bumping the theme, update `THEME_VERSION` in `Makefile`, diff the theme's `baseof.html`, `single.html` and `partials/utils/featured.html` against the overrides in `layouts/`, and check the variables in `static/custom.css` still exist.
- Do upgrades on a branch and open a PR; Netlify builds a deploy preview to review before merging to `main`.
