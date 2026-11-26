"""Replay ten seconds of target recovery after each reference-confirmed ID break."""
import argparse
import csv
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from evaluate_redbox_recovery import read_samples


def center(rect):
    return (rect[2:] + rect[:2]) / 2


def choose(history, birds, elapsed):
    time, rect, _ = history[-1]
    size = rect[2:] - rect[:2]
    diagonal = np.linalg.norm(size)
    if min(size) <= 0:
        return None
    origin = center(rect)
    predicted = origin
    if len(history) > 1:
        first_time, first_rect, _ = history[0]
        velocity = (origin - center(first_rect)) / (time - first_time)
        predicted = origin + velocity * min(elapsed, 1.0)
    ranked = []
    for track, (candidate, hist) in birds.items():
        wh = candidate[2:] - candidate[:2]
        if min(wh) <= 0 or hist is None:
            continue
        distance = np.linalg.norm(center(candidate) - predicted) / diagonal
        scale = abs(math.log(wh.prod() / size.prod()))
        colour = min(cv2.compareHist(past, hist, cv2.HISTCMP_BHATTACHARYYA)
                     for _, _, past in history)
        score = distance + .35 * scale + colour
        if colour <= .55 and scale <= math.log(2) and score <= .85:
            ranked.append((score, track))
    ranked.sort()
    if not ranked or (len(ranked) > 1 and ranked[1][0] - ranked[0][0] < .20):
        return None
    return ranked[0][1]


def trial(rows, labels, seed, bird, old):
    history = []
    for k in range(seed, max(-1, seed - 4), -1):
        row = rows[k]
        if old not in row['birds'] or rows[seed]['seconds'] - row['seconds'] > 4:
            break
        rect, hist = row['birds'][old]
        if hist is not None:
            history.append((row['seconds'], rect, hist))
    history.reverse()
    outcomes = {n: dict(first_correct=None, wrong=False, unverified=False, shown=False) for n in (1, 2)}
    previous = None
    for row in rows[seed + 1:]:
        dt = row['seconds'] - rows[seed]['seconds']
        if dt > 10:
            break
        pick = choose(history, row['birds'], dt) if history else None
        for n, outcome in outcomes.items():
            if pick is None or (n == 2 and pick != previous):
                continue
            outcome['shown'] = True
            observed = labels[row['frame']]
            if observed.get(bird) == pick:
                if outcome['first_correct'] is None:
                    outcome['first_correct'] = round(dt, 3)
            elif pick in observed.values():
                outcome['wrong'] = True
            else:
                outcome['unverified'] = True
        previous = pick
    return outcomes


def evaluate(rows, path):
    labels = defaultdict(dict)
    with gzip.open(path, 'rt') as f:
        for r in csv.DictReader(f):
            if r['matched_tracker_id']:
                labels[int(r['source_frame'])][int(r['reference_id'])] = int(r['matched_tracker_id'])
    last = {}
    events = []
    censored = 0
    for i, row in enumerate(rows):
        for bird, track in labels[row['frame']].items():
            if bird in last:
                k, old = last[bird]
                start = rows[k]['seconds']
                if old != track and row['seconds'] - start <= 10:
                    if rows[-1]['seconds'] - start < 10:
                        censored += 1
                    else:
                        events.append(dict(seed=start, bird=bird, old_id=old, new_id=track,
                                           rules=trial(rows, labels, k, bird, old)))
            last[bird] = (i, track)
    summary = {}
    for n in (1, 2):
        hits = [e['rules'][n] for e in events]
        summary[n] = {f'correct_by_{s}s': sum(h['first_correct'] is not None and h['first_correct'] <= s
                                               for h in hits) for s in (3, 5, 10)}
        summary[n].update(any_wrong=sum(h['wrong'] for h in hits), any_unverified=sum(h['unverified'] for h in hits),
                          never_shown=sum(not h['shown'] for h in hits),
                          clean_correct=sum(h['first_correct'] is not None and not h['wrong'] and not h['unverified']
                                            for h in hits))
    return dict(trials=len(events), incomplete_windows=censored, summary=summary, events=events)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video', 'tracks', 'labels', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = evaluate(read_samples(args.video, args.tracks), args.labels)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
