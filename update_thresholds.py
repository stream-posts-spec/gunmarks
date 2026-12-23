"""Stáhne z oficiálního Wargaming API hranice poškození pro značky na hlavni (EU) do thresholds.json."""
import json, os, sys, time, urllib.parse, urllib.request

API = 'https://api.worldoftanks.eu/wot/'
PERCENTILES = (20, 40, 55, 65, 75, 85, 95, 100)  # přesně ty body, které Wargaming ukládá
MIN_TANKS = 300  # méně znamená výpadek API, starou tabulku pak nepřepisovat


def call(method, **params):
    params['application_id'] = os.environ['WG_APP_ID'].strip()
    for attempt in range(4):
        try:
            # POST: klíč se tak neobjeví v adrese ani v chybové hlášce.
            with urllib.request.urlopen(API + method + '/', urllib.parse.urlencode(params).encode(), timeout=30) as r:
                answer = json.load(r)
            if answer['status'] == 'ok':
                return answer['data']
            problem = answer['error'].get('message')
        except (OSError, ValueError) as e:
            problem = type(e).__name__
        time.sleep(2 ** attempt)
    sys.exit('Wargaming API: %s: %s' % (method, problem))


def build(tank_ids, fetch):
    tanks, updated = {}, 0
    for i in range(0, len(tank_ids), 100):  # víc než 100 tanků na dotaz API nedovolí
        data = fetch(tank_ids[i:i + 100])
        updated = max(updated, data.get('updated_at') or 0)
        for tank, row in (data.get('distribution') or {}).items():
            values = [(row or {}).get(str(p)) for p in PERCENTILES]
            if all(values) and values == sorted(values):
                tanks[tank] = values
    return {'percentiles': PERCENTILES, 'updated': updated, 'tanks': dict(sorted(tanks.items(), key=lambda t: int(t[0])))}


if __name__ == '__main__':
    ids = sorted(int(t) for t in call('encyclopedia/vehicles', fields='tank_id', tier='5,6,7,8,9,10,11'))
    table = build(ids, lambda part: call('tanks/mastery', distribution='damage',
                                         percentile=','.join(map(str, PERCENTILES)), tank_id=','.join(map(str, part))))
    print('tanků v encyklopedii: %d, s hranicemi: %d, data z: %s' % (
        len(ids), len(table['tanks']), time.strftime('%Y-%m-%d', time.gmtime(table['updated']))))
    if len(table['tanks']) < MIN_TANKS:
        sys.exit('Podezřele málo tanků, tabulku nechávám být.')
    with open('thresholds.json', 'w') as f:
        json.dump(table, f, separators=(',', ':'))
