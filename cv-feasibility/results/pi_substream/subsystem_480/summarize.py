import csv
import json
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path('scripts').resolve()))
from behavioral_digital_twin import BehavioralDigitalTwin
base = Path('results/pi_substream/subsystem_480')
twin = BehavioralDigitalTwin()
durations = []
alerts = []
for idx in range(300):
    shift = 20 * (idx % 2)
    dets = [dict(track_id=i+1, box=[30 + (i % 6)*35+shift, 50+(i//6)*35, 25, 25], confidence=.95) for i in range(24)]
    dets.append(dict(track_id=25, box=[740,380,75,24],confidence=.96))
    t = time.perf_counter()
    alerts.extend(twin.update(detections=dets, frame_wh=(854,480), zone_activity=.45,now=1000+idx*5))
    durations.append((time.perf_counter()-t)*1000)
stats = dict(tracks=len(twin.birds), updates=len(durations), median_ms=statistics.median(durations), p95_ms=sorted(durations)[284], max_ms=max(durations), alerts=alerts)
(base/'twin_25_tracks.json').write_text(json.dumps(stats,indent=2))
summary = json.loads((base/'summary.json').read_text())
extra = json.loads((base/'extra.json').read_text())
with (base/'timeseries.csv').open() as stream:
    rows = list(csv.DictReader(stream))
mon = (base/'thermal_1s.log').read_text().splitlines()
therm = [int(s)/1000 for s in mon if s.isdigit() and len(s)<7]
flags = sorted(set(s for s in mon if s.startswith('throttled=')))
temps = [float(r['cpu_temp_c']) for r in rows if r['cpu_temp_c']]
rss = extra['rss']
stable = [v for t,v,b in rss if t>=120]
due = [round(float(row['slot_due_s'])) for row in rows]
late = [round(float(row['slot_due_s'])) for row in rows if float(row['finished_s'])>float(row['slot_due_s'])+1]
report = dict(summary=summary, peak_sampled_c=max(temps+therm), thermal_1s_samples=len(therm), thermal_1s_flags=flags, last_sampled_c=temps[-1], missing_slots=sorted(set(range(0,600,1))-set(due)), late_slots=late, buffer_peak_mib=max(b for t,v,b in rss)/2**20, rss_first_mib=rss[0][1]/1024, rss_peak_mib=max(v for t,v,b in rss)/1024, rss_after_2min_start_mib=stable[0]/1024, rss_after_2min_end_mib=stable[-1]/1024, rss_after_2min_range_mib=(max(stable)-min(stable))/1024, exports=extra['exports'], twin=stats)
(base/'report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
