#!/usr/bin/env bash
# Verify a post on the live site after merging.
# Usage: check_live.sh /blog/<year>/<slug>/
# Waits up to ~7.5 min for the production deploy, then checks the page, sitemap, feed,
# <title>, og:image and that every image on the page loads.
set -u
SITE=https://johnhenriksson.se
path=${1:?usage: check_live.sh /blog/<year>/<slug>/}
url=$SITE$path

for _ in $(seq 1 30); do
  [ "$(curl -s -o /dev/null -w '%{http_code}' "$url")" = 200 ] && break
  sleep 15
done

fail=0
code=$(curl -s -o /dev/null -w '%{http_code}' "$url")
echo "page: $code $url"; [ "$code" = 200 ] || fail=1

html=$(curl -s "$url")
echo "title: $(grep -o '<title>[^<]*' <<<"$html" | sed 's/<title>//')"
og=$(grep -oE 'og:image"? content="?[^" >]+' <<<"$html" | head -1 | sed -E 's/.*content="?//')
echo "og:image: ${og:-MISSING}"; [ -n "$og" ] || fail=1

curl -s "$SITE/sitemap.xml" | grep -q "$path" && echo "sitemap: yes" || { echo "sitemap: NO"; fail=1; }
curl -s "$SITE/feed.xml" | grep -q "$path" && echo "feed: yes" || { echo "feed: NO"; fail=1; }

total=0; bad=0
while read -r src; do
  [ -z "$src" ] && continue
  case $src in http*) ;; /*) src=$SITE$src ;; *) src=$url$src ;; esac
  total=$((total + 1))
  c=$(curl -s -o /dev/null -w '%{http_code}' "$src")
  [ "$c" = 200 ] || { echo "image $c: $src"; bad=$((bad + 1)); }
done < <(grep -oE 'src="?[^" >]+\.(webp|png|jpe?g|gif|svg)' <<<"$html" | sed -E 's/src="?//' | sort -u)
echo "images: $((total - bad))/$total load"; [ "$bad" = 0 ] || fail=1

exit $fail
