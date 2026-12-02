# CLAUDE.md

Personal tech blog of John Henriksson, published at https://johnhenriksson.se/.
Topics: NetApp ONTAP, VMware/vSphere, Veeam, Proxmox, Terraform/Packer/Ansible, Kubernetes, homelab.

## Stack

- **Hugo** static site generator, built on Netlify with Hugo `0.171.0` (pinned in `netlify.toml`).
- **Theme:** [hugo-geekblog](https://github.com/thegeeklab/hugo-geekblog) `v6.0.1` (requires Hugo >= 0.160).
  - The theme is **not** in git. `make doc` / `make doc-assets` downloads the release tarball into `themes/` (git-ignored), pinned by `THEME_VERSION` in the `Makefile`.
- **Hosting/CI:** GitHub (`git@github.com:johnhenriksson/johnhenrikssonblog.git`) → Netlify. Pushing to `main` deploys to production. Deploy previews and branch deploys use `hugo --gc --minify` (previews also `--buildFuture`).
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

- `hugo.toml` – site config (baseURL, `locale`, theme, taxonomies `tags`/`authors`, Atom output, goldmark `unsafe = true`, class-based syntax highlighting).
- `netlify.toml` – build command, Hugo version and per-context build commands.
- `content/blog/<YYYY>/<slug>/index.md` – posts as **page bundles**; images live next to `index.md` (sometimes in an `img/` subfolder).
- `content/about/index.md` – About page (`type: page`).
- `data/menu/extra.yml` – header menu (Blog, About).
- `layouts/_default/single.html` – overrides the theme's single page (based on theme v6.0.1; feature-image banner removed, Disqus added).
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
   description: One-sentence summary (optional, used in listings/SEO)
   tags: []        # optional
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
   Plain markdown images (`![alt](image.png)`) also work.
4. YouTube: `{{< youtube VIDEO_ID >}}`.
5. Mermaid and other theme shortcodes are available (raw HTML is allowed in markdown).
6. Style: practical, first-person how-to posts in English — state tested versions (e.g. "tested with ONTAP 9.17.1 and Veeam v12.3.2"), short intro, numbered steps, `##` sections, code blocks with a language tag.

To keep a post out of the repo/site without deleting it locally, it can be listed in `.gitignore` under "unwanted blog posts" (as done for the Proxmox NFS post), or set `draft: true`.

## Conventions & gotchas

- Commit messages are short and informal; commit/push only when asked — pushing to `main` publishes the site.
- The working copy is synced from macOS and picks up AppleDouble `._*` files and `.DS_Store`; both are git-ignored. Never force-add them.
- `disablePathToLower = true`: URL paths keep the folder name's case — keep slugs lowercase kebab-case.
- When bumping Hugo, update `HUGO_VERSION` in `netlify.toml` (check the theme's `min_version`). When bumping the theme, update `THEME_VERSION` in `Makefile`, diff the theme's `layouts/_default/single.html` against the override, and check the variables in `static/custom.css` still exist.
- Do upgrades on a branch and open a PR; Netlify builds a deploy preview to review before merging to `main`.
