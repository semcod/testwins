from pathlib import Path
import json
from .events import verify as verify_events
from .reports import ReportManifestV1
from .util import confined, file_digest

def verify_descriptor(root: Path, manifest: dict, report: dict) -> dict:
    """Identity consistency between the descriptor, the manifest and the report.

    A run whose hashes are self-consistent can still be produced by a buggy
    producer; this layer checks identity rather than integrity.
    """
    from .reports import EvidenceV1
    path = root/'evidence.json'
    if not path.is_file():
        raise ValueError('Missing evidence descriptor')
    descriptor = EvidenceV1.from_dict(json.loads(path.read_text('utf-8')))
    if (descriptor.execution_id != manifest.get('execution_id')
            or descriptor.run_id != report.get('run_id')):
        raise ValueError('Evidence descriptor identity mismatch')
    if report.get('execution_id') not in (None, descriptor.execution_id):
        raise ValueError('Report execution id mismatch')
    if descriptor.digests.get('report') != manifest['report_sha256']:
        raise ValueError('Evidence descriptor report digest mismatch')
    return descriptor.to_dict()


def verify_run(root: Path) -> dict:
    manifest=json.loads((root/'manifest.json').read_text('utf-8'))
    # Shape is checked by the typed model; the authority boundary stays explicit here.
    ReportManifestV1.from_dict(manifest)
    if manifest.get('schema')!='testwins.report-manifest/v1' or manifest.get('authority')!='none':
        raise ValueError('Unsupported manifest or invalid authority')
    if file_digest(root/'report.json')!=manifest['report_sha256']:raise ValueError('Report digest mismatch')
    seen=set()
    for e in manifest['evidence']:
        if e['path'] in seen:raise ValueError('Duplicated evidence path')
        seen.add(e['path']);p=confined(root,e['path'])
        if not p.is_file() or p.stat().st_size!=e['bytes'] or file_digest(p)!=e['sha256']:
            raise ValueError('Evidence integrity failure: '+e['path'])
    result=verify_events(root)
    if 'evidence.json' in seen:
        # The descriptor is the ingest envelope: its identity must match the run it describes.
        verify_descriptor(root,manifest,json.loads((root/'report.json').read_text('utf-8')))
    events=[json.loads(line) for line in (root/'logs/audit.jsonl').read_text('utf-8').splitlines()]
    if len(events)<2 or events[0]['eventType']!='testwins.run_started' or events[-1]['eventType']!='testwins.run_completed':
        raise ValueError('Missing run lifecycle boundary events')
    required={'report.json','manifest.json','proposals.json'}
    if not required<={e['path'] for e in events[-1]['evidence']}:raise ValueError('Missing final evidence anchors')
    return dict(result,files=len(seen),manifest='verified',authenticity='not signed; hashes detect modification, not a malicious full rewrite')
