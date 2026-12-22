#!/usr/bin/env python3
"""Validate passive NDJSON and write CSV. Offline/stdin only; opens no device."""
import argparse
import csv
import json
import sys
from pathlib import Path

SCHEMA = 'bilcapture.passive.v1'
STATUSES = {'OK','SATURATED','BUS_ERROR','WRONG_IDENTITY','CONFIG_MISMATCH',
            'STALE_VALID','VALID_TIMEOUT','SHUTDOWN_FAILED','SLEEPING'}
FIELDS = ['schema','synthetic','seq','status','fresh','shutdown_verified',
          'atime','gain','elapsed_ms','c','r','g','b']

def validate(row, previous, synthetic):
    if not isinstance(row, dict) or set(row) != set(FIELDS):
        raise ValueError('unexpected protocol fields')
    if row['schema'] != SCHEMA or type(row['synthetic']) is not bool or row['synthetic'] != synthetic:
        raise ValueError('schema or synthetic/recorded provenance mismatch')
    if type(row['seq']) is not int or not 0 < row['seq'] <= 0xFFFFFFFF or row['seq'] <= previous:
        raise ValueError('non-increasing sequence; capture restarts separately')
    if row['status'] not in STATUSES or type(row['fresh']) is not bool or type(row['shutdown_verified']) is not bool:
        raise ValueError('invalid status or flags')
    if type(row['atime']) is not int or type(row['gain']) is not int or row['atime'] != 246 or row['gain'] != 1:
        raise ValueError('unexpected sensor configuration')
    if type(row['elapsed_ms']) is not int or not 0 <= row['elapsed_ms'] <= 0xFFFFFFFF:
        raise ValueError('invalid duration')
    good = row['status'] in {'OK', 'SATURATED'}
    if row['fresh'] != good or (good and not row['shutdown_verified']):
        raise ValueError('inconsistent freshness/shutdown')
    vals = [row[k] for k in ('c','r','g','b')]
    if good:
        if any(type(v) is not int or not 0 <= v <= 65535 for v in vals):
            raise ValueError('invalid raw channels')
        if (max(vals) >= 10240) != (row['status'] == 'SATURATED'):
            raise ValueError('inconsistent saturation status')
        if row['elapsed_ms'] < 93:
            raise ValueError('sample shorter than required acquisition waits')
    elif any(v is not None for v in vals):
        raise ValueError('fault row contains numeric data')
    if row['status'] == 'SLEEPING' and not row['shutdown_verified']:
        raise ValueError('unverified sleep')
    if row['status'] == 'SHUTDOWN_FAILED' and row['shutdown_verified']:
        raise ValueError('inconsistent shutdown fault')
    return row['seq']

def convert(lines, output, synthetic):
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    previous = 0
    count = 0
    for lineno, line in enumerate(lines, 1):
        if not line.strip() or line.startswith('#'):
            continue
        if len(line) > 4096:
            raise ValueError(f'line {lineno}: record too long')
        try:
            row = json.loads(line)
            previous = validate(row, previous, synthetic)
        except (ValueError, TypeError) as exc:
            raise ValueError(f'line {lineno}: {exc}') from exc
        writer.writerow(row)
        output.flush()
        count += 1
    if not count:
        raise ValueError('no valid protocol rows')
    return count

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', default='-', help='NDJSON file or stdin (-); no serial port is opened')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--source', required=True, choices=['synthetic','recorded'])
    args = parser.parse_args()
    source = None
    try:
        source = sys.stdin if args.input == '-' else open(args.input, encoding='utf-8')
        # Exclusive create protects earlier captures. Partial files remain visibly .partial on failure.
        partial = args.output.with_name(args.output.name + '.partial')
        if args.output.exists():
            raise FileExistsError(f'refusing overwrite: {args.output}')
        with partial.open('x', encoding='utf-8', newline='') as dest:
            count = convert(source, dest, args.source == 'synthetic')
        # Exclusive final output also prevents a racing overwrite.
        with args.output.open('x', encoding='utf-8', newline='') as dest:
            dest.write(partial.read_text(encoding='utf-8'))
        partial.unlink()
        print(f'{count} rows saved ({args.source}); no hardware accessed', file=sys.stderr)
    except (ValueError, OSError) as exc:
        print(f'CAPTURE_FAILED: {exc}', file=sys.stderr)
        return 2
    finally:
        if source is not None and source is not sys.stdin:
            source.close()
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
