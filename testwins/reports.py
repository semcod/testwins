"""Typed, versioned models for the report artifacts Testwins writes.

A model fixes the payload shape and the schema identifier so consumers stop
parsing ad-hoc dictionaries. A model verifies nothing: hash, manifest and event
chain checks stay in :mod:`testwins.verification`, acceptance stays in
:mod:`testwins.gate`, and no model grants authority.

Every model preserves the keys it does not name, so ``from_dict(p).to_dict()``
returns the original payload and no producer has to change.
"""
from __future__ import annotations
import collections.abc as abc
import json
import types
import typing
from dataclasses import MISSING, dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any, ClassVar, Mapping, get_args, get_origin, get_type_hints

REPORT = 'testwins.report/v1'
API_REPORT = 'testwins.api-report/v1'
TUI_REPORT = 'testwins.tui-report/v1'
TASK_RESULT = 'testwins.task-result/v1'
GATE = 'testwins.gate/v1'
MANIFEST = 'testwins.report-manifest/v1'
EVIDENCE = 'testwins.evidence/v1'
VUI_TRANSCRIPT = 'testwins.vui-transcript/v1'
VUI_REPORT = 'testwins.vui-report/v1'

GATE_STATUSES = ('passed', 'failed', 'incomplete')
CELL_STATUSES = ('observed', 'failed', 'incomplete')
CHECK_STATUSES = ('passed', 'failed', 'blocked', 'not_run')

EXTRA = 'unknown'


class ReportSchemaError(ValueError):
    """A payload does not match the declared report dialect."""


def _fail(path: str, expected: str, value: Any) -> ReportSchemaError:
    return ReportSchemaError(f'{path}: expected {expected}, got {type(value).__name__}')


def _union_args(annotation: Any) -> tuple[Any, ...] | None:
    if get_origin(annotation) in (types.UnionType, typing.Union):
        return get_args(annotation)
    return None


def _is_mapping(annotation: Any) -> bool:
    """``typing.Mapping[...]`` resolves to ``collections.abc.Mapping``, not ``dict``."""
    if annotation in (dict, Mapping):
        return True
    return isinstance(annotation, type) and issubclass(annotation, abc.Mapping)


def _convert(annotation: Any, value: Any, path: str) -> Any:
    if annotation is Any or annotation is object:
        return value
    union = _union_args(annotation)
    if union is not None:
        if value is None and type(None) in union:
            return None
        first: ReportSchemaError | None = None
        for option in union:
            if option is type(None):
                continue
            try:
                return _convert(option, value, path)
            except ReportSchemaError as error:
                first = first or error
        # Report the concrete member error, not just the union label.
        raise first or _fail(path, ' or '.join(_label(o) for o in union if o is not type(None)), value)
    if annotation is None or annotation is type(None):
        if value is not None:
            raise _fail(path, 'null', value)
        return None
    origin = get_origin(annotation)
    if origin in (tuple, list):
        item = (get_args(annotation) or (Any,))[0]
        if not isinstance(value, (list, tuple)):
            raise _fail(path, 'array', value)
        return tuple(_convert(item, entry, f'{path}[{index}]') for index, entry in enumerate(value))
    if _is_mapping(annotation) or _is_mapping(origin):
        if not isinstance(value, abc.Mapping):
            raise _fail(path, 'object', value)
        return {key: entry for key, entry in value.items()}
    if is_dataclass(annotation):
        return annotation.from_dict(value)
    if annotation is bool:
        if type(value) is not bool:
            raise _fail(path, 'boolean', value)
        return value
    if annotation is int:
        if type(value) is not int:
            raise _fail(path, 'integer', value)
        return value
    if annotation is float:
        if type(value) not in (int, float):
            raise _fail(path, 'number', value)
        return float(value)
    if annotation is str:
        if not isinstance(value, str):
            raise _fail(path, 'string', value)
        return value
    return value


def _label(annotation: Any) -> str:
    if is_dataclass(annotation):
        return annotation.schema_id
    if annotation is bool:
        return 'boolean'
    if annotation is int:
        return 'integer'
    if annotation is str:
        return 'string'
    return getattr(annotation, '__name__', str(annotation))


def _plain(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return value.to_dict()
    if isinstance(value, Mapping):
        return {str(key): _plain(entry) for key, entry in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(entry) for entry in value]
    return value


def _json_schema(annotation: Any) -> dict:
    if annotation is Any or annotation is object:
        return {}
    union = _union_args(annotation)
    if union is not None:
        options = [_json_schema(option) for option in union if option is not type(None)]
        if type(None) in union:
            options.append({'type': 'null'})
        return options[0] if len(options) == 1 else {'oneOf': options}
    origin = get_origin(annotation)
    if origin in (tuple, list):
        entry = (get_args(annotation) or (Any,))[0]
        return {'type': 'array', 'items': _json_schema(entry)}
    if _is_mapping(annotation) or _is_mapping(origin):
        return {'type': 'object'}
    if is_dataclass(annotation):
        return schema(annotation)
    if annotation is bool:
        return {'type': 'boolean'}
    if annotation is int:
        return {'type': 'integer'}
    if annotation is float:
        return {'type': 'number'}
    if annotation is str:
        return {'type': 'string'}
    return {}


class ReportModel:
    """Shared conversion surface: schema check, strict types, unknown keys kept.

    ``requires_schema`` is true only for a top-level artifact: nested models are
    fragments of their parent payload and carry no ``schema`` key of their own.
    """

    schema_id: ClassVar[str] = ''
    requires_schema: ClassVar[bool] = True

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> Any:
        if not isinstance(payload, abc.Mapping):
            raise ReportSchemaError('report payload must be a JSON object')
        if cls.requires_schema:
            declared = payload.get('schema')
            if declared != cls.schema_id:
                raise ReportSchemaError(
                    f'unsupported report schema {declared!r}; expected {cls.schema_id!r}')
        hints = get_type_hints(cls)
        known = {item.name for item in fields(cls)}
        values: dict[str, Any] = {}
        for item in fields(cls):
            if item.name == EXTRA:
                continue
            absent = (item.default is MISSING
                      and item.default_factory is MISSING)  # type: ignore[misc]
            if item.name not in payload:
                if absent:
                    raise ReportSchemaError(
                        f'missing required field {item.name!r} in {cls.schema_id}')
                continue
            values[item.name] = _convert(hints[item.name], payload[item.name], item.name)
        values[EXTRA] = {key: value for key, value in payload.items() if key not in known}
        model = cls(**values)
        # Presence is remembered so ``to_dict`` returns exactly the keys it read.
        object.__setattr__(model, '_present', frozenset(payload))
        return model

    def to_dict(self) -> dict[str, Any]:
        present = getattr(self, '_present', None)
        data = {key: _plain(value) for key, value in self.unknown.items()}
        for item in fields(self):
            if item.name == EXTRA:
                continue
            if present is not None and item.name not in present:
                continue
            data[item.name] = _plain(getattr(self, item.name))
        return data


class NestedModel(ReportModel):
    """A fragment inside a top-level artifact: it carries no ``schema`` key."""

    requires_schema: ClassVar[bool] = False


@dataclass
class GateV1(ReportModel):
    schema_id: ClassVar[str] = GATE
    schema: str
    status: str
    exit_code: int
    expected_checks: int
    passed_checks: int
    failed_checks: int
    blocked_checks: int
    reasons: tuple[str, ...]
    scope: str
    confirmation_possible: bool = True
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class CoverageV1(NestedModel):
    schema_id: ClassVar[str] = REPORT
    expected_cells: int
    observed_cells: int
    incomplete_cells: int
    state: str
    unit: str
    scope: str
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class SummaryV1(NestedModel):
    schema_id: ClassVar[str] = REPORT
    confirmed: int
    candidate: int
    suppressed: int
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class AppRevisionV1(NestedModel):
    """Declared identity of the tested application; never proof of deployment."""

    schema_id: ClassVar[str] = REPORT
    revision: str | None = None
    kind: str = 'declared'
    required: bool = False
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class CellV1(NestedModel):
    schema_id: ClassVar[str] = REPORT
    id: str
    browser: str
    device: str
    transport: str
    status: str
    complete: bool
    observed_scenes: int
    expected_scenes: int
    confirmed: int
    candidates: int
    failed_checks: int
    performance_failures: int
    errors: tuple[Mapping[str, Any], ...] = ()
    scope_gaps: tuple[Mapping[str, Any], ...] = ()
    version: str | None = None
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class CheckV1(NestedModel):
    schema_id: ClassVar[str] = REPORT
    cell: str
    repeat: int
    scene: str
    step: str
    status: str
    ux_required: bool = False
    before: str | None = None
    after: str | None = None
    ux: Mapping[str, Any] = field(default_factory=dict, repr=False)
    ux_evidence: str | None = None
    download: Mapping[str, Any] | None = None
    download_evidence: str | None = None
    exception_type: str | None = None
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class FindingV1(NestedModel):
    schema_id: ClassVar[str] = REPORT
    id: str
    rule: str
    title: str
    message: str
    selectors: tuple[str, ...]
    severity: str
    stage: str
    status: str
    confidence: float
    reproduced_cells: tuple[str, ...]
    occurrences: tuple[Mapping[str, Any], ...] = ()
    suppression: Mapping[str, Any] | None = None
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class BusinessFieldV1(NestedModel):
    """One declared business value observed in the collected evidence."""

    schema_id: ClassVar[str] = REPORT
    id: str
    selector: str
    status: str
    stage: str | None = None
    value: str | None = None
    sha256: str | None = None
    matched: bool | None = None
    observed: Mapping[str, Any] = field(default_factory=dict, repr=False)
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class BusinessResultV1(NestedModel):
    """Exported business outcome; absence and disagreement are explicit states."""

    schema_id: ClassVar[str] = REPORT
    required: bool = False
    status: str = 'skipped'
    digest: str | None = None
    fields: tuple[BusinessFieldV1, ...] = ()
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class EvidenceV1(ReportModel):
    """Ingest envelope: execution identity plus recomputable digests."""

    schema_id: ClassVar[str] = EVIDENCE
    schema: str
    execution_id: str
    run_id: str
    project: str
    created: str
    tool_version: str
    app_revision: AppRevisionV1 | None = None
    gate: Mapping[str, Any] = field(default_factory=dict, repr=False)
    coverage: Mapping[str, Any] = field(default_factory=dict, repr=False)
    digests: Mapping[str, Any] = field(default_factory=dict, repr=False)
    note: str | None = None
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class VuiTurnV1(NestedModel):
    schema_id: ClassVar[str] = VUI_TRANSCRIPT
    role: str
    text: str
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class VuiTranscriptV1(ReportModel):
    schema_id: ClassVar[str] = VUI_TRANSCRIPT
    schema: str
    id: str
    turns: tuple[VuiTurnV1, ...]
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class VuiReportV1(ReportModel):
    schema_id: ClassVar[str] = VUI_REPORT
    schema: str
    id: str
    roles: tuple[str, ...]
    ordered: bool
    status: str
    differences: tuple[Mapping[str, Any], ...] = ()
    reference_digest: str | None = None
    observed_digest: str | None = None
    reference_turns: int = 0
    observed_turns: int = 0
    reasons: tuple[str, ...] = ()
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ReportV1(ReportModel):
    schema_id: ClassVar[str] = REPORT
    schema: str
    run_id: str
    created: str
    project: str
    tool_version: str
    config_hash: str
    matrix: str
    # Observation payloads stay verbatim until their own typed contract exists.
    environment: Mapping[str, Any] = field(default_factory=dict, repr=False)
    snapshots: tuple[Mapping[str, Any], ...] = ()
    overlay_observations: tuple[Mapping[str, Any], ...] = ()
    sticky_observations: tuple[Mapping[str, Any], ...] = ()
    observation_stability: Mapping[str, Any] = field(default_factory=dict, repr=False)
    ux_strategy: Any = None
    execution_id: str | None = None
    app_revision: AppRevisionV1 | None = None
    business_result: BusinessResultV1 | None = None
    cell_plan: tuple[str, ...] = ()
    check_plan: tuple[Mapping[str, Any], ...] = ()
    cells: tuple[CellV1, ...] = ()
    checks: tuple[CheckV1, ...] = ()
    findings: tuple[FindingV1, ...] = ()
    coverage: CoverageV1 | None = None
    summary: SummaryV1 | None = None
    gate: GateV1 | None = None
    limitations: tuple[str, ...] = ()
    run_gaps: tuple[Mapping[str, Any], ...] = ()
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ApiCheckV1(NestedModel):
    schema_id: ClassVar[str] = API_REPORT
    id: str
    status: str
    response_status: int | None = None
    response_bytes: int | None = None
    response_sha256: str | None = None
    duration_ms: float | None = None
    reasons: tuple[str, ...] = ()
    exception_type: str | None = None
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ApiReportV1(ReportModel):
    schema_id: ClassVar[str] = API_REPORT
    schema: str
    id: str
    scope: str
    created: str
    config_sha256: str
    status: str
    plan: tuple[str, ...]
    checks: tuple[ApiCheckV1, ...]
    privacy: str
    exit_code: int | None = None
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class TuiFindingV1(NestedModel):
    schema_id: ClassVar[str] = TUI_REPORT
    rule: str
    severity: str
    message: str
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class TuiReportV1(ReportModel):
    schema_id: ClassVar[str] = TUI_REPORT
    schema: str
    status: str
    exit_code: int
    cols: int
    rows: int
    boxes: tuple[Mapping[str, Any], ...] = ()
    findings: tuple[TuiFindingV1, ...] = ()
    missing_text: tuple[str, ...] = ()
    matched_text: Mapping[str, Any] = field(default_factory=dict, repr=False)
    lines: tuple[str, ...] = ()
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class TaskResultV1(ReportModel):
    schema_id: ClassVar[str] = TASK_RESULT
    schema: str
    status: str
    task_id: str | None = None
    project_key: str | None = None
    timestamp: str | None = None
    backend: str | None = None
    exit_code: int | None = None
    reason: str | None = None
    exception_type: str | None = None
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ManifestEvidenceV1(NestedModel):
    schema_id: ClassVar[str] = MANIFEST
    path: str
    sha256: str
    bytes: int
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class ReportManifestV1(ReportModel):
    schema_id: ClassVar[str] = MANIFEST
    schema: str
    authority: str
    report: str
    report_sha256: str
    execution_id: str | None = None
    evidence_descriptor: str | None = None
    coverage: CoverageV1 | None = None
    assessment: str | None = None
    gate: GateV1 | None = None
    app_revision: AppRevisionV1 | None = None
    business_result: BusinessResultV1 | None = None
    evidence: tuple[ManifestEvidenceV1, ...] = ()
    wellmanifest_logs: Mapping[str, Any] = field(default_factory=dict, repr=False)
    wellmanifest_docs: Mapping[str, Any] = field(default_factory=dict, repr=False)
    redaction: Mapping[str, Any] = field(default_factory=dict, repr=False)
    unknown: Mapping[str, Any] = field(default_factory=dict, repr=False)


MODELS: dict[str, type[ReportModel]] = {
    REPORT: ReportV1,
    API_REPORT: ApiReportV1,
    TUI_REPORT: TuiReportV1,
    TASK_RESULT: TaskResultV1,
    GATE: GateV1,
    MANIFEST: ReportManifestV1,
    EVIDENCE: EvidenceV1,
    VUI_TRANSCRIPT: VuiTranscriptV1,
    VUI_REPORT: VuiReportV1,
}

FILENAMES: dict[str, str] = {
    REPORT: 'report.v1',
    API_REPORT: 'api-report.v1',
    TUI_REPORT: 'tui-report.v1',
    TASK_RESULT: 'task-result.v1',
    GATE: 'gate.v1',
    MANIFEST: 'report-manifest.v1',
    EVIDENCE: 'evidence.v1',
    VUI_TRANSCRIPT: 'vui-transcript.v1',
    VUI_REPORT: 'vui-report.v1',
}

SCHEMA_ROOT = Path(__file__).with_name('schemas')


def parse(schema_id: str, payload: Mapping[str, Any]) -> ReportModel:
    """Parse ``payload`` with the model registered for ``schema_id``."""
    try:
        model = MODELS[schema_id]
    except KeyError:
        raise ReportSchemaError(f'unsupported report schema {schema_id!r}') from None
    return model.from_dict(payload)


def schema(model: type[ReportModel]) -> dict:
    """JSON Schema for one model; ``additionalProperties`` stays open on purpose."""
    hints = get_type_hints(model)
    properties: dict[str, Any] = {}
    required: list[str] = []
    for item in fields(model):
        if item.name == EXTRA:
            continue
        if item.name == 'schema':
            properties[item.name] = {'const': model.schema_id, 'type': 'string'}
        else:
            properties[item.name] = _json_schema(hints[item.name])
        if item.default is MISSING and item.default_factory is MISSING:  # type: ignore[misc]
            required.append(item.name)
    document = {'type': 'object', 'required': required, 'properties': properties,
                'additionalProperties': True}
    if model.requires_schema:
        document['$schema'] = 'https://json-schema.org/draft/2020-12/schema'
        document['$id'] = model.schema_id
        document['title'] = model.schema_id
    return document


def schema_documents() -> dict[str, str]:
    """Committed schema files as ``{'report.v1.schema.json': text}``."""
    return {f'{FILENAMES[schema_id]}.schema.json':
            json.dumps(schema(model), indent=2, sort_keys=True, ensure_ascii=False) + '\n'
            for schema_id, model in MODELS.items()}


def write_schemas(directory: Path | None = None) -> list[Path]:
    """Write the schema documents; the committed copies must match them."""
    target = Path(directory) if directory is not None else SCHEMA_ROOT
    target.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in sorted(schema_documents().items()):
        path = target/name
        path.write_text(text, 'utf-8')
        written.append(path)
    return written

