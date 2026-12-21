"""Reproduce the descriptive pooling check for Supplementary Table S8e.

Run python3 pooled_sensitivity.py path/to/bci_20260909T031855Z.zip
or pass a folder of clean prediction CSVs. Uses the Python standard library.
Pooled V_eff describes a mixture of nine fitted systems. It has no individual
operating interpretation. Thresholds are inclusive and minimum support is 30.
"""
import csv
import io
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

thresholds = range(4, 10)

def records(source, name):
    if source.is_dir():
        raw = (source / name).read_bytes()
    else:
        with ZipFile(source) as archive:
            matches = [n for n in archive.namelist() if n.endswith('/final/predictions/' + name)]
            if len(matches) != 1:
                raise ValueError(f'Expected one final prediction file for {name}')
            raw = archive.read(matches[0])
    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    if not rows or any(r['artifact_flag'] != '0' or r['session_T_or_E'] != 'E' or
                       r['subject'] + '_' + r['decoder'] + '_predictions.csv' != name for r in rows):
        raise ValueError(f'Unexpected evaluation records for {name}')
    return rows

def curve(rows):
    actual = Counter(r['true_class'] for r in rows)
    predicted = Counter(r['predicted_class'] for r in rows)
    hits = Counter(r['true_class'] for r in rows if r['true_class'] == r['predicted_class'])
    if len(actual) != 4 or set(predicted) - set(actual):
        raise ValueError('Unexpected class labels')
    # Cross multiply F1 = 2 TP / (actual + predicted) to avoid rounding.
    return [sum(actual[c] >= 30 and 20 * hits[c] >= t * (actual[c] + predicted[c])
                for c in actual) for t in thresholds]

def main(source):
    reference = None
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['decoder', 'statistic', 'n_trials', *[f'{t / 10:.2f}' for t in thresholds]])
    for decoder in ('primary', 'fbcsp'):
        subjects = [records(source, f'S{i:02d}_{decoder}_predictions.csv') for i in range(1, 10)]
        all_rows = [row for subject in subjects for row in subject]
        trials = {row['trial_uid']: row['true_class'] for row in all_rows}
        if len(trials) != 2368 or len(trials) != len(all_rows) or (reference is not None and trials != reference):
            raise ValueError('Expected 2368 unique and matching retained trials per decoder')
        reference = trials
        counts = [sum(n > 0 for n in col) for col in zip(*(curve(sub) for sub in subjects))]
        out.writerow([decoder, 'pooled qualifying classes out of 4', len(all_rows), *curve(all_rows)])
        out.writerow([decoder, 'subjects with any qualifying class out of 9', len(all_rows), *counts])

if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Pass the executed BCI ZIP or the clean predictions folder.')
    main(Path(sys.argv[1]))
