#!/usr/bin/env python3
"""Reconcile two saved TapTap receipts. No network calls or writes."""
from argparse import ArgumentParser
import json
from pathlib import Path


def result(path):
    receipt = json.loads(path.read_text(encoding='utf-8'))
    if receipt.get('ok') is not True or receipt.get('dry_run'):
        raise ValueError('A successful live receipt is required')
    r = receipt['data']['result']
    if not isinstance(r, dict):
        raise ValueError('Unsupported receipt format')
    return r


def reconcile(submission, detail, version):
    submitted = result(submission)
    current = result(detail)
    if submitted.get('status') != 'reviewing' or not submitted.get('audit_id'):
        raise ValueError('No review acceptance in submission receipt')
    sid = str(submitted.get('version_id') or '')
    if (not sid or sid != str(current.get('version_id')) or
            sid != str(current.get('revision')) or version != current.get('version')):
        raise ValueError('Version conflict. Read the submitted version by its exact version name')
    state = current.get('status')
    if state not in ('draft', 'reviewing', 'online', 'rejected', 'manual_ready', 'scheduled', 'offline'):
        raise ValueError('Unrecognized state. Inspect current official schema')
    return dict(version=version, version_id=sid, audit_id=submitted['audit_id'],
                status=state, online_at_readback=state == 'online',
                published_event_in_history=any(i.get('event') == 'published' for i in current.get('logs', [])),
                public_availability='not_checked')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('submission', type=Path)
    parser.add_argument('detail', type=Path)
    parser.add_argument('--version', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(reconcile(args.submission, args.detail, args.version), ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
