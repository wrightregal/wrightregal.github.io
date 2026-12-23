"""Keep the "Listen again" section of index.html on the latest Pic & Mix.

Reads Mixcloud's public list of Regal Radio uploads (newest first, no login),
picks the shows whose title starts with ours, and rewrites the parts of
index.html between the AUTO comments. The Christmas Selection Box gets its own
button once it has been uploaded; the button then stays until it is taken out. If Mixcloud can't be read, or nothing
matches, the page is left exactly as it is.
"""
import datetime
import html
import json
import re
import sys
import urllib.parse
import urllib.request

API = "https://api.mixcloud.com/regalradio/cloudcasts/?limit=100"
SHOW = "A Wright Regal Pic & Mix"
MAX_PAGES = 5
EARLIER = 4
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def normalise(title):
    """Treat &, and, 'n' and Pic'n'Mix as the same thing."""
    text = re.sub(r"[^a-z0-9&]+", " ", html.unescape(title).lower())
    text = re.sub(r"&|\band\b", " n ", text)
    text = text.replace("picnmix", "pic n mix")
    return " ".join(text.split())


def show_date(item):
    """The date in the title, or the upload date if the title has none."""
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})", item["name"])
    if m and m[2].capitalize() in MONTHS:
        return datetime.date(int(m[3]), MONTHS.index(m[2].capitalize()) + 1, int(m[1]))
    return datetime.date.fromisoformat(item["created_time"][:10])


def pick(items):
    """Our shows, newest first, one per date."""
    found = {}
    for item in items:
        if not (normalise(item["name"]) + " ").startswith(normalise(SHOW) + " "):
            continue
        if not re.fullmatch(r"/regalradio/[^/\s\"<>]+/", item["key"]):
            continue
        found.setdefault(show_date(item), item["key"])
    return sorted(found.items(), reverse=True)


def pick_special(items):
    """The newest upload of the Selection Box, or None if it isn't there yet."""
    for item in items:
        title = normalise(item["name"])
        if title.startswith("a wright regal") and "selection box" in title:
            if re.fullmatch(r"/regalradio/[^/\s\"<>]+/", item["key"]):
                return item["key"]
    return None


def fetch():
    items, url = [], API
    for _ in range(MAX_PAGES):
        request = urllib.request.Request(url, headers={"User-Agent": "show-website-listen-again"})
        with urllib.request.urlopen(request, timeout=30) as response:
            page = json.load(response)
        items += page["data"]
        url = page.get("paging", {}).get("next", "")
        if len(pick(items)) > EARLIER or not url.startswith("https://api.mixcloud.com/"):
            break
    return items


def link(key):
    return html.escape("https://www.mixcloud.com" + key)


def day(date):
    return f"{date.day} {MONTHS[date.month - 1]}"


def replace_block(page, name, content):
    pattern = rf"(<!-- AUTO:{name} -->\n).*?([ \t]*<!-- /AUTO:{name} -->)"
    page, count = re.subn(pattern, lambda m: m[1] + content + m[2], page, flags=re.S)
    if count != 1:
        raise SystemExit(f"Expected one AUTO:{name} block, found {count}")
    return page


def render(page, shows):
    date, key = shows[0]
    feed = urllib.parse.quote(urllib.parse.unquote(key), safe="")
    page = replace_block(page, "player", (
        '    <iframe class="mix" title="Play the latest A Wright Regal Pic &amp; Mix on Mixcloud"'
        ' loading="lazy" allow="autoplay; encrypted-media"'
        ' src="https://player-widget.mixcloud.com/widget/iframe/?hide_cover=1&amp;light=0&amp;feed='
        f'{feed}"></iframe>\n'))
    page = replace_block(page, "latest", (
        f"          <p>{date.strftime('%A')} {day(date)} {date.year}</p>\n"
        f'          <a class="btn orange small" href="{link(key)}"><svg class="ic" aria-hidden="true">'
        '<use href="#i-play"/></svg>Play on Mixcloud</a>\n'))
    return replace_block(page, "earlier", "".join(
        f'          <li><a href="{link(k)}">{day(d)}</a></li>\n' for d, k in shows[1:EARLIER + 1]))


def render_special(page, key):
    return replace_block(page, "special", (
        '    <div class="special">\n'
        '      <svg class="gift" aria-hidden="true"><use href="#i-gift"/></svg>\n'
        '      <div>\n'
        '        <h3>A Wright Regal Christmas Selection Box</h3>\n'
        '        <p>Our Christmas morning special: Christmas hits, a game or two and your festive stories.</p>\n'
        '      </div>\n'
        f'      <a class="btn" href="{link(key)}"><svg class="ic" aria-hidden="true">'
        '<use href="#i-play"/></svg>Open the Selection Box</a>\n'
        '    </div>\n'))


def main():
    try:
        items = fetch()
        shows, special = pick(items), pick_special(items)
    except (OSError, ValueError, KeyError) as error:
        print(f"::warning::Mixcloud could not be read, page left alone: {error}")
        return
    if not shows:
        print("::warning::No Pic & Mix shows found on Mixcloud, page left alone")
        return
    print("Latest on Mixcloud:", *shows[0])
    with open("index.html", encoding="utf-8") as f:
        before = f.read()
    after = render(before, shows)
    if special:
        print("Selection Box on Mixcloud:", special)
        after = render_special(after, special)
    if after != before:
        with open("index.html", "w", encoding="utf-8") as f:
            f.write(after)


if __name__ == "__main__":
    sys.exit(main())
