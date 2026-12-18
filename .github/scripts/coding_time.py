"""Render the profile from aggregate minutes, keeping private activity out of Git."""
from datetime import datetime
from itertools import zip_longest
import json
from pathlib import Path
import re
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).with_name('coding_time.json')
BADGE = 'https://wakatime.com/badge/user/e9d16d74-e01d-4a37-8086-9257e0bde1c2.svg'
START, END = '<!--START_SECTION:waka-->', '<!--END_SECTION:waka-->'


def parse_badge(svg):
    match = re.search(r'>([\d,]+) hrs?(?: (\d+) mins?)?</text>', svg)
    if not match:
        raise ValueError('Unrecognized WakaTime badge')
    return int(match[1].replace(',', '')) * 60 + int(match[2] or 0)


def update(state, badge, year):
    years = state['minutes']
    previous = max(map(int, years))
    if year < previous or year > previous + 1:
        raise ValueError('Check annual rollover manually')
    delta = badge - state['badge_minutes']
    # If WakaTime later folds the external import into its public total,
    # avoid crediting those same minutes again.
    pending = state.get('pending_badge_minutes', 0)
    if pending and pending <= delta <= pending + 7 * 24 * 60:
        delta -= pending
        state['pending_badge_minutes'] = 0
    if delta < 0 or delta > 7 * 24 * 60:
        raise ValueError('Unexpected WakaTime change. Check for historical adjustments.')
    years[str(year)] = years.get(str(year), 0) + delta
    state['badge_minutes'] = badge


def label(minutes):
    return f'{minutes // 60:,}h {minutes % 60:02d}m'


def bar(value, peak, width):
    units = round(width * 8 * value / peak)
    solid, part = divmod(units, 8)
    fill = '█' * solid + ' ▏▎▍▌▋▊▉'[part].strip()
    return fill.ljust(width, '░')


def render(state):
    years = state['minutes']
    languages = state['language_seconds']
    total = sum(languages.values())
    left = [f'{"Coding time":<38}{label(sum(years.values())):>10}']
    right = [f'{"Languages":<38}{"Share":>10}']
    for year, minutes in sorted(years.items()):
        left.append(f'{year}  {bar(minutes, max(years.values()), 30)}  {label(minutes):>10}')
    for name, seconds in languages.items():
        right.append(f'{name:<10}  {bar(seconds, max(languages.values()), 28)}  {seconds / total:6.2%}')
    lines = [f'{a:<48}      {b}'.rstrip() for a, b in zip_longest(left, right, fillvalue='')]
    lines.insert(1, '')
    return '\n'.join([START, '', '```text', *lines, '```', '', END])


def write(state):
    path = ROOT / 'README.md'
    original = path.read_text()
    if original.count(START) != 1 or original.count(END) != 1 or original.index(END) < original.index(START):
        raise ValueError('Missing or ambiguous README markers')
    path.write_text(original.partition(START)[0] + render(state) + original.partition(END)[2])
    DATA.write_text(json.dumps(state, indent=2) + '\n')


if __name__ == '__main__':
    state = json.loads(DATA.read_text())
    with urlopen(BADGE, timeout=30) as response:
        badge = parse_badge(response.read().decode())
    update(state, badge, datetime.now(ZoneInfo('America/Los_Angeles')).year)
    write(state)
