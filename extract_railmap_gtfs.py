"""Reduce official Swiss GTFS to RhB trains, preserving exact stops and service dates.
Inputs remain local; no credentials or device dumps are read.
"""
import csv,io,json,zipfile,datetime as dt,hashlib,argparse
from pathlib import Path

def rows(z,name,allowed=None):
    with io.TextIOWrapper(z.open(name),encoding='utf-8-sig',newline='') as f:
        header=next(csv.reader(f))
        def lines():
            for line in f:
                if not line.strip():continue
                if allowed is None or line.split(',',1)[0].strip('"') in allowed:yield line
        yield from csv.DictReader(lines(),fieldnames=header)

def date(s):return dt.datetime.strptime(s,'%Y%m%d').date()
def seconds(s):
    h,m,s=map(int,s.split(':'));return h*3600+m*60+s

def extract(path,out):
    z=zipfile.ZipFile(path)
    feed=next(rows(z,'feed_info.txt'));print('Feed',feed,flush=True)
    agencies={r['agency_id'] for r in rows(z,'agency.txt') if r['agency_name']=='Rhätische Bahn'}
    assert agencies,'No RhB agency'
    routes={r['route_id'] for r in rows(z,'routes.txt') if r['agency_id'] in agencies and (r['route_type']=='2' or 100<=int(r['route_type'])<200)}
    trips={r['trip_id']:r for r in rows(z,'trips.txt',routes)}
    print('RhB trip variants',len(trips),flush=True)
    services={r['service_id'] for r in trips.values()}
    calendars={r['service_id']:r for r in rows(z,'calendar.txt',services)}
    exceptions={s:{} for s in services}
    for r in rows(z,'calendar_dates.txt',services):exceptions[r['service_id']][r['date']]=int(r['exception_type'])
    start=max(date(feed['feed_start_date']),dt.date.today());end=date(feed['feed_end_date'])
    dates=[start+dt.timedelta(days=i) for i in range((end-start).days+1)]
    weekdays=['monday','tuesday','wednesday','thursday','friday','saturday','sunday']
    active={}
    for s in services:
        cal=calendars.get(s);days=[]
        for day in dates:
            key=day.strftime('%Y%m%d');exception=exceptions[s].get(key)
            on=exception==1 if exception is not None else bool(cal and cal['start_date']<=key<=cal['end_date'] and cal[weekdays[day.weekday()]]=='1')
            if on:days.append(key)
        active[s]=days
    trips={k:r for k,r in trips.items() if active[r['service_id']]}
    stops={r['stop_id']:r for r in rows(z,'stops.txt')}
    sequences={t:[] for t in trips}
    for i,r in enumerate(rows(z,'stop_times.txt',set(trips))):
        if not r['arrival_time'] or not r['departure_time']:raise ValueError('Missing stop times')
        sequences[r['trip_id']].append((int(r['stop_sequence']),r['stop_id'],seconds(r['arrival_time']),seconds(r['departure_time'])))
    print('Stop sequences read',sum(map(len,sequences.values())),flush=True)
    used=set();result=[]
    for tid,seq in sequences.items():
        seq.sort();assert len(seq)>=2,tid
        assert all(a<=d and (i==0 or a>=seq[i-1][3]) for i,(_,s,a,d) in enumerate(seq)),tid
        used.update(s for _,s,a,d in seq)
        result.append({'id':tid,'number':trips[tid]['trip_short_name'],'dates':active[trips[tid]['service_id']],'stops':[[s,a,d] for _,s,a,d in seq]})
    # Frequency-based services must be explicitly expanded, never silently approximated.
    freq=[r for r in rows(z,'frequencies.txt',set(trips))]
    assert not freq,'RhB frequency trips require expansion'
    payload={'feed':feed,'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'start':str(start),'end':str(end),'stops':{s:stops[s] for s in used},'trips':result}
    out.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf8')
    print('Wrote',out,len(used),'stops',len(result),'trips',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('year',type=int);a=p.parse_args()
    extract(Path(f'.local/railmap/gtfs-{a.year}.zip'),Path(f'.local/railmap/rhb-{a.year}.json'))
