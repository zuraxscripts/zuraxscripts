"""Generate two self-contained SVGs from public GitHub REST data."""
from calendar import month_abbr
from collections import Counter
from datetime import datetime, date, timedelta, timezone
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError

USER = 'zuraxscripts'
DEST = Path(__file__).resolve().parents[2] / 'assets'
INK, MUTED, ACCENT = '#fff0df', '#c5aa92', '#ff912e'


def pages(path, **params):
    page = 1
    while True:
        query = urlencode(dict(params, per_page=100, page=page))
        req = Request('https://api.github.com/' + path + '?' + query,
                      headers={'Accept': 'application/vnd.github+json',
                               'User-Agent': 'zuraxscripts-profile'})
        if os.getenv('GH_TOKEN'):
            req.add_header('Authorization', 'Bearer ' + os.environ['GH_TOKEN'])
        with urlopen(req, timeout=30) as response:
            rows = json.load(response)
        if not isinstance(rows, list):
            raise ValueError('Expected a list from GitHub')
        yield from rows
        if len(rows) < 100:
            break
        page += 1


def months(today):
    last = today.year * 12 + today.month - 1
    return [date(i // 12, i % 12 + 1, 1) for i in range(last - 11, last + 1)]


def projects(repos):
    return [r for r in repos if not r['private'] and not r['fork']
            and r['name'].lower() != USER]


def collect(today):
    repos = list(pages(f'users/{USER}/repos', type='owner'))
    if not repos:
        raise ValueError('No repositories returned')
    since = months(today)[0].isoformat() + 'T00:00:00Z'
    dates = []
    for repo in projects(repos):
        if repo['pushed_at'] and repo['pushed_at'] < since:
            continue
        name = quote(repo['name'], safe='')
        try:
            for c in pages(f'repos/{USER}/{name}/commits', author=USER, since=since):
                dates.append(c['commit']['committer']['date'])
        except HTTPError as err:
            if err.code != 409 or repo.get('size') != 0:
                raise
    return repos, dates


def label(x, y, value, size=14, color=INK, bold=500, anchor='start', mono=False):
    family = 'monospace' if mono else 'Arial, sans-serif'
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{family}" '
            f'font-size="{size}" font-weight="{bold}" fill="{color}">{escape(str(value))}</text>')


def box(x, y, w, h, color, radius=3):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{color}"/>')


def panel(title, note, values):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="420" height="286" '
             'viewBox="0 0 420 286" role="img">', f'<title>{escape(title)}</title>',
             '<rect x=".5" y=".5" width="419" height="285" rx="14" fill="#101010" stroke="#49301e"/>',
             box(21, 21, 4, 17, ACCENT, 2), label(34, 36, title, 18, INK, 700),
             label(398, 35, note, 12, MUTED, 500, 'end', True)]
    for i, (n, key) in enumerate(values):
        x = [21, 155, 286][i]
        parts += [label(x, 81, n, 30, ACCENT if i == 0 else INK, 700),
                  label(x, 101, key, 13, MUTED)]
    parts.append(box(21, 117, 378, 1, '#49301e'))
    return parts


def render(repos, dates, today):
    repos = projects(repos)
    span = months(today)
    valid = [date.fromisoformat(d[:10]) for d in dates]
    valid = [d for d in valid if span[0] <= d <= today]
    days = sorted(set(valid))
    best = run = 0
    prev = None
    for d in days:
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    counts = Counter(d.replace(day=1) for d in valid)
    peak = max(counts.values(), default=1)
    left = panel('Commit history', '12 MONTHS',
                 [(len(valid), 'Commits'), (len(days), 'Active days'), (f'{best}d', 'Best streak')])
    for i, month in enumerate(span):
        x, n = 34 + i * 32, counts[month]
        height = round(n / peak * 80) if n else 0
        left.append(box(x-10, 155, 20, 84, '#292019', 4))
        if n:
            left.append(f'<g class="bar" style="animation-delay:{i*65}ms">' +
                        box(x-10, 239-max(4,height), 20, max(4,height), ACCENT if n == peak else '#ee732a') + '</g>')
            left.append(label(x, 229-max(4,height), n, 12, INK, 600, 'middle'))
        left.append(label(x, 263, month_abbr[month.month], 11.5, MUTED, 500, 'middle'))
    right = panel('Public projects', today.strftime('%d %b %Y').upper(),
                  [(len(repos), 'Repositories'), (sum(r['stargazers_count'] for r in repos), 'Stars'),
                   (sum(r['forks_count'] for r in repos), 'Forks received')])
    langs = Counter(r['language'] for r in repos if r['language'])
    rows = sorted(langs.items(), key=lambda x: (-x[1], x[0]))
    if len(rows) > 6:
        rows = rows[:5] + [('Other', sum(n for lang, n in rows[5:]))]
    right.append(label(21, 143, 'Primary language by repository', 14, MUTED, 600))
    for i, (lang, n) in enumerate(rows):
        y = 164 + i * 20
        color = ['#ff8b23', '#ffb165', '#ffcf93', '#ed7927', '#dc621b', '#ba4f17'][i]
        short = lang if len(lang) <= 14 else lang[:13] + '…'
        right += [label(21, y, short, 13), box(133, y-9, 231, 8, '#292019', 4),
                  f'<g class="lang" style="animation-delay:{i*95}ms">' +
                  box(133, y-9, max(2,round(231*n/rows[0][1])), 8, color, 4) + '</g>',
                  label(398, y, n, 13, INK, 600, 'end')]
    css = """<style>
@media (prefers-reduced-motion:no-preference) {
 .bar {transform-box:fill-box;transform-origin:bottom left;animation:up 1s ease-out both}
 .lang {transform-box:fill-box;transform-origin:left center;animation:across 1.25s ease-out both}
 @keyframes up {from{transform:scaleY(0)}to{transform:scaleY(1)}}
 @keyframes across {from{transform:scaleX(0)}to{transform:scaleX(1)}}
}</style>"""
    left.insert(1, css)
    right.insert(1, css)
    daily = Counter(valid)
    grid = ['<svg xmlns="http://www.w3.org/2000/svg" width="860" height="184" viewBox="0 0 860 184">',
            '<title>Public commits by day · UTC</title>',
            box(0,0,860,184,'#101010',14),
            label(23,31,'Daily commits',18,INK,700),
            label(837,30,span[0].strftime('%b %Y')+' – '+today.strftime('%d %b %Y'),13,MUTED,500,'end',True)]
    start = span[0] - timedelta(days=span[0].weekday())
    end = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    cols = ((end-start).days+6)//7
    path = []
    step = 810/(cols-1)
    for col in range(cols):
        x = round(24 + col*step)
        for row in (range(7) if col%2==0 else range(6,-1,-1)):
            day = start + timedelta(days=7*col+row)
            y = 48 + row*15
            if day < span[0] or day >= end:
                continue
            n = daily[day]
            shade = '#292019' if day<=today else '#191511'
            if n:
                shade = ['#9e4622','#d7601a','#ff8a2c','#ffbe65'][min(3,n.bit_length()-1)]
            grid.append(box(x-6,y,12,12,shade,2))
            if day.day == 1:
                grid.append(label(x-6,172,month_abbr[day.month],12,MUTED))
            if day <= today:
                path.append(f'{x} {y+6}')
    if path:
        grid.append("""<style>
        .snake {opacity:0}
        @media (prefers-reduced-motion:no-preference) {
          .snake {opacity:1; animation:trace 21s linear infinite}
          @keyframes trace { from{stroke-dashoffset:42}to{stroke-dashoffset:-1000} }
        }</style>""")
        for width, color, length in [(7,'#ff912e',32),(7,'#ffdc9a',8)]:
            grid.append(f'<path class="snake" d="M{" L".join(path)}" fill="none" stroke="{color}" '
                        f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" '
                        f'pathLength="1000" stroke-dasharray="{length} 1050"/>')
    return {f'{name}.svg': '\n'.join(parts + ['</svg>', ''])
            for name, parts in [('activity', left), ('projects', right), ('calendar', grid)]}


if __name__ == '__main__':
    today = datetime.now(timezone.utc).date()
    for name, svg in render(*collect(today), today).items():
        (DEST / name).write_text(svg, encoding='utf-8')
