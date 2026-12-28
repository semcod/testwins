"""A failed required assertion can never be downgraded by visual deduplication or confidence."""
from __future__ import annotations
from collections import Counter
from typing import Any

KEYS=('cell','repeat','scene','step')


def identity(row: dict) -> tuple:
    return tuple(row[k] for k in KEYS)


def plan_checks(cfg: dict, scenes: list[dict], cells: list[str]) -> list[dict]:
    return [dict(cell=cell,repeat=repeat,scene=scene['id'],step=step['id'], **({'ux_required': True} if 'ux' in step else {}))
            for cell in cells for repeat in range(1,cfg['capture']['repeats']+1)
            for scene in scenes for step in scene.get('steps',[])]


def evaluate(report: Any) -> dict:
    """Accept a typed model or a dictionary; a typed report never bypasses a check."""
    if hasattr(report,'to_dict'):report=report.to_dict()
    incomplete=[];failures=[]
    if report.get('schema')!='testwins.report/v1':incomplete.append('unsupported_report_schema')
    # A required application revision must be present; absent is unbound, never a pass.
    revision=report.get('app_revision') or {}
    if isinstance(revision,dict) and revision.get('required') is True:
        declared=revision.get('revision')
        if not isinstance(declared,str) or not declared.strip():
            incomplete.append('app_revision_unbound')
    # A declared business result must be observed; an expected value must match.
    # A mismatch is failed evidence (the outcome is wrong), not incomplete evidence.
    business=report.get('business_result') or {}
    if isinstance(business,dict):
        state=business.get('status')
        if business.get('required') is True and state in ('missing','conflict','skipped',None):
            incomplete.append('business_result_'+str(state or 'missing'))
        if any(isinstance(row,dict) and row.get('matched') is False
               for row in business.get('fields') or []):
            failures.append('business_result_mismatch')
    checks=report.get('checks',[]);plan=report.get('check_plan')
    counts=Counter(c.get('status') for c in checks)
    if not isinstance(plan,list):
        incomplete.append('missing_check_plan');plan=[]
    try:
        expected=[identity(x) for x in plan];actual=[identity(x) for x in checks]
        if len(set(expected))!=len(expected) or len(set(actual))!=len(actual): incomplete.append('duplicate_check_identity')
        if set(expected)!=set(actual):incomplete.append('missing_or_unplanned_check')
    except (KeyError,TypeError):incomplete.append('invalid_check_identity')
    if any(c.get('status') not in ('passed','failed') for c in checks):incomplete.append('blocked_or_unexecuted_required_check')
    if counts['failed']:failures.append('required_assertion_failed')
    ux_expected = {tuple(c.get(k) for k in KEYS) for c in plan if c.get('ux_required') and all(type(c.get(k)) in (str, int) for k in KEYS)}
    for c in checks:
        if all(type(c.get(k)) in (str, int) for k in KEYS) and tuple(c.get(k) for k in KEYS) in ux_expected:
            status = c.get('ux', {}).get('status')
            if status not in ('passed', 'failed'): incomplete.append('ux_not_observed')
            if status == 'failed': failures.append('ux_contract_failed')
    cells=report.get('cells',[])
    cell_plan=report.get('cell_plan')
    if not cells or not isinstance(cell_plan,list) or not cell_plan:incomplete.append('missing_cell_plan_or_execution')
    elif Counter(c.get('id') for c in cells)!=Counter(cell_plan) or len(set(cell_plan))!=len(cell_plan):incomplete.append('cell_plan_mismatch')
    if report.get('coverage',{}).get('state')!='complete' or any(not c.get('complete') for c in cells):incomplete.append('incomplete_observation_scope')
    if report.get('run_gaps'):incomplete.append('run_gaps')
    if report.get('summary',{}).get('confirmed',0):failures.append('confirmed_visual_violation')
    cell_repeats: dict[str, set[int]] = {}
    if isinstance(cell_plan, list):
        for cid in cell_plan:
            if isinstance(cid, str) and cid:
                cell_repeats.setdefault(cid, set())
    unscoped_repeats: set[int] = set()
    for row in (*plan, *checks, *(report.get('snapshots') or ())):
        if isinstance(row, dict) and type(row.get('repeat')) is int and row.get('repeat') > 0:
            cid = row.get('cell')
            if not (isinstance(cid, str) and cid):
                meta = row.get('meta')
                if isinstance(meta, dict) and meta.get('browser') and meta.get('device'):
                    cid = f"{meta['browser']}-{meta['device']}"
                else:
                    cid = None
            if cid is not None:
                cell_repeats.setdefault(cid, set()).add(row['repeat'])
            else:
                unscoped_repeats.add(row['repeat'])
    cells_with_data = [rs for rs in cell_repeats.values() if rs]
    if cells_with_data:
        confirmation_possible = all(len(rs) >= 2 for rs in cells_with_data)
    elif unscoped_repeats:
        confirmation_possible = len(unscoped_repeats) >= 2
    else:
        confirmation_possible = True
    summary = report.get('summary') or {}
    unconfirmable_visual = (not confirmation_possible and isinstance(summary, dict) and bool(summary.get('candidate', 0)))
    performance=[s['performance'] for s in report.get('snapshots',[]) if s.get('performance')]
    if any(x.get('status')=='incomplete' for x in performance):incomplete.append('performance_not_observed')
    if any(x.get('status')=='failed' for x in performance):failures.append('performance_budget_failed')
    reasons=incomplete+failures+(['visual_confirmation_impossible'] if unconfirmable_visual else [])
    status='incomplete' if incomplete or (unconfirmable_visual and not failures) else 'failed' if failures else 'passed'
    return {'schema':'testwins.gate/v1','status':status,'exit_code':{'passed':0,'failed':1,'incomplete':2}[status],
            'expected_checks':len(plan),'passed_checks':counts['passed'],'failed_checks':counts['failed'],
            'blocked_checks':sum(v for k,v in counts.items() if k not in ('passed','failed')),
            'reasons':sorted(set(reasons)),
            'scope':'all planned mandatory UI assertions, declared budgets and configured visual observations; not universal application correctness',
            'confirmation_possible':confirmation_possible}
