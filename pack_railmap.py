"""Package an offline/public RhB timetable; stdlib only. No device or private data."""
import argparse,datetime as dt,json,struct,zlib,hashlib
from pathlib import Path
EPOCH=dt.date(1970,1,1)
def pack(inputs,start=None):
    feeds=[json.loads(p.read_text(encoding='utf8')) for p in inputs]
    start=start or min(dt.date.fromisoformat(d['start']) for d in feeds)
    end=max(dt.date.fromisoformat(d['end']) for d in feeds)
    count=(end-start).days+1;assert 1<=count<=740
    stations={int(r['didok']):r for d in feeds for r in d['stops'].values()}
    ids=sorted(stations);indices={s:i for i,s in enumerate(ids)}
    # Merge identical schedules over different services/years to avoid duplicate lights.
    merged={}
    for data in feeds:
        for trip in data['trips']:
            seq=tuple((indices[int(data['stops'][s]['didok'])],a//60,b//60) for s,a,b in trip['stops'])
            assert all(a%60==0 and b%60==0 for s,a,b in trip['stops'])
            days=merged.setdefault((trip['number'],seq),set())
            days.update((dt.datetime.strptime(s,'%Y%m%d').date()-start).days for s in trip['dates'] if start<=dt.datetime.strptime(s,'%Y%m%d').date()<=end)
    calendars=[];calindices={};trips=[];records=[]
    for (number,seq),days in merged.items():
        if not days:continue
        bits=bytearray((count+7)//8)
        for day in days:bits[day//8]|=1<<(day%8)
        bits=bytes(bits)
        if bits not in calindices:calindices[bits]=len(calendars);calendars.append(bits)
        trips.append((len(records),len(seq),calindices[bits]));records.extend(seq)
    assert len(trips)<65536 and len(ids)<256 and len(calendars)<65536
    generated=int(dt.datetime.now(dt.timezone.utc).timestamp())
    raw=bytearray(struct.pack('<4sIIIHHHHI',b'RHT1',(start-EPOCH).days,(end-EPOCH).days,generated,len(ids),len(calendars),len(trips),0,len(records)))
    for sid in ids:
        r=stations[sid];raw+=struct.pack('<Iii',sid,round(float(r['stop_lon'])*1e6),round(float(r['stop_lat'])*1e6))
    raw+=b''.join(calendars)
    for trip in trips:raw+=struct.pack('<IHH',*trip)
    for row in records:raw+=struct.pack('<HHH',*row)
    blob=struct.pack('<4sII',b'RHZ1',len(raw),zlib.crc32(raw))+zlib.compress(raw,9)
    assert len(blob)<=56000, f'Update exceeds two-slot storage budget: {len(blob)}'
    manifest={'format':'RHZ1','generated_utc':dt.datetime.fromtimestamp(generated,dt.timezone.utc).isoformat(),'valid_from':str(start),'valid_to':str(end),'sha256':hashlib.sha256(blob).hexdigest(),'bytes':len(blob),'raw_bytes':len(raw),'stations':len(ids),'trips':len(trips),'stop_times':len(records),'calendars':len(calendars),'source':'opentransportdata.swiss / SBB SKI','feeds':[d['feed'] for d in feeds],'source_sha256':[d['source_sha256'] for d in feeds]}
    return blob,manifest,{sid:stations[sid] for sid in ids}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('inputs',nargs='+',type=Path);p.add_argument('--out',type=Path,default=Path('output/railmap-data'));p.add_argument('--start',type=dt.date.fromisoformat);a=p.parse_args()
    b,m,s=pack(a.inputs,a.start);a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'timetable.rhz').write_bytes(b);(a.out/'manifest.json').write_text(json.dumps(m,indent=2),encoding='utf8')
    Path('.local/railmap/station-index.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(m,indent=2))
