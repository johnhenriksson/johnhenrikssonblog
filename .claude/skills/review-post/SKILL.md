---
name: review-post
description: Review and publish a blog post John has dropped into content/blog/ - fix front matter, file name, alt text, captions, links, code blocks; verify against the companion GitHub repo; build and visually check; open a PR; after "merge it", merge and verify the live page. Use when John says he has added a new post/article and asks to check it.
---

# Review a new blog post

The rules themselves (front matter, description length, tags, alt text, links) live in
`CLAUDE.md` under "Writing a new post", "SEO rules" and "Reviewing a post John has added".
Read those sections first; this skill is the procedure.

## 1. Find the post

```bash
git status --short | grep -v '\._'
```

New posts show up as an untracked folder under `content/blog/<year>/<slug>/`. Ignore `._*`
files (macOS sync) and anything already git-ignored (unwanted posts in `.gitignore`).

## 2. Read everything before changing anything

- The markdown file (whatever it's called) and the list of images with dimensions (`file img/*`).
- **Open every screenshot** with Read. Alt text and captions must come from what the image
  shows, and captions must match the image (drafts sometimes reuse a screenshot for the wrong step).
- Cross-check details visible in screenshots (request numbers, names, levels, versions)
  against the text and the example command output.

## 3. Check the companion repo (if the post links one)

```bash
gh api repos/johnhenriksson/<repo>/contents --jq '.[].name'
gh api repos/johnhenriksson/<repo>/contents/<path> --jq .content | base64 -d > <scratch>/<file>
```

Compare every file name, env var, rule ID/level, port, path and service user the post
mentions with the code (env example, rule XML, systemd unit, main script). Report mismatches;
don't silently change technical claims you can't verify. Say so instead.

## 4. Report, then fix

Give John a short list of issues found. If he asked to "check" only, stop and wait; once he says
fix / open a PR, do all of it on a branch (`post-<slug>`):

- Rename to `index.md` with plain `mv` (untracked file; `git mv -k` silently skips it).
- Front matter: title (~60 chars, product + version for how-tos), `date` = today,
  `description` 120–160 chars (count it), 2–4 tags from the fixed list. Remove the `# H1`.
- Descriptive alt text on every image; fix captions that don't match their screenshot.
- Descriptive link text instead of bare/bold URLs; internal links to related posts
  (site-relative paths). Remove `#hashtag` lines. Ask for missing LinkedIn URLs (or drop the line).
- Code block languages (`text` for ONTAP/device CLIs, `bash`, `yaml`, `xml`, ...).
- Tables with an empty header row get real headers. American spelling.

Do edits with a Python script that asserts each old string occurs exactly once. That way
a typo fails loudly instead of being skipped.

## 5. Build and look at it

Hugo isn't installed system-wide; use the pinned version from `netlify.toml` in the scratchpad
(see CLAUDE.md "Commands"). Then:

```bash
<scratch>/hugo --gc --minify -d <scratch>/out --cacheDir <scratch>/cache   # must have no WARN/ERROR
python3 -m http.server 8765 -d <scratch>/out >/dev/null 2>&1 & echo $! > <scratch>/http.pid
<scratch>/pw/bin/python .claude/skills/review-post/check_images.py http://localhost:8765 /blog/<year>/<slug>/ <scratch>
kill "$(cat <scratch>/http.pid)"
```

The script reports image count, distorted images (rendered ratio vs natural ratio) and
horizontal overflow at 1280 px and 390 px, and saves screenshots of the top of the page at
both widths to the output dir. **Look at the screenshots** (Read them), at minimum the title area
and one table/code block on mobile. Stop the server by PID as above. Don't use
`pkill -f http.server`: the pattern also matches the calling shell and kills it.

Playwright venv setup is in CLAUDE.md ("Look at the rendered pages...").

## 6. Commit and open the PR

- Stage only the post's `index.md` and its images (never `._*` or `.DS_Store`).
- Short commit message, e.g. `New post: <title>`, plus the attribution trailer.
- PR body: list the fixes made on top of the draft and what was verified (repo checks, build,
  visual check). Give John the preview URL:
  `https://deploy-preview-<PR#>--johnhenriksson.netlify.app/blog/<year>/<slug>/`
  (first build takes a few minutes: no image cache on Netlify).
- **Don't merge** until John says so.

## 7. After "merge it"

```bash
gh pr checks <PR#>                      # deploy-preview should be "pass"
gh pr merge <PR#> --merge --delete-branch && git checkout -q main && git pull -q
.claude/skills/review-post/check_live.sh /blog/<year>/<slug>/
```

`check_live.sh` waits for the production deploy, then checks the page returns 200, is in the
sitemap and feed, has the right `<title>` and an `og:image`, and that every image loads.
Report the live URL to John.

## 8. Learnings

If the review surfaced a new kind of problem, offer to add it to the checklist in `CLAUDE.md`
("Reviewing a post John has added").
