"""Plain Playwright pages must not be mistaken for FrameSurface wrappers.

Playwright's Page has a `frame()` method, so `hasattr(page, 'frame')` is
always true and the runner called `page.frame.evaluate(...)` on a bound
method: axe never ran ("axe-core did not complete") and URL assertions on
ordinary pages failed.
"""
from urllib.parse import urlsplit
from testwins import cli
from testwins.config import load
from testwins.detectors import from_axe
from testwins.frames import FrameSurface
from testwins.runner import _surface


class PlainPage:
    def frame(self, name=None, url=None):  # same shape as playwright Page.frame
        return None


def test_plain_page_is_its_own_surface():
    page = PlainPage()
    assert _surface(page) is page


def test_frame_surface_resolves_to_its_frame():
    frame = object()
    surface = FrameSurface(page=None, handle=None, frame=frame, definition={}, masks=[], box={'width': 1, 'height': 1})
    assert _surface(surface) is frame


def test_cli_url_with_path_and_color_scheme_loads_without_audit_yaml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = cli.parser().parse_args([
        'run', '--url', 'https://example.com/login/connect.html?scope=control#tokens-section',
        '--color-scheme', 'dark', '--headless',
    ])
    parts = urlsplit(args.url)
    target_path = (parts.path or '/') + (f'?{parts.query}' if parts.query else '') + (f'#{parts.fragment}' if parts.fragment else '')
    cfg = load(args.config, base_url=f'{parts.scheme}://{parts.netloc}', color_scheme=args.color_scheme,
               routes=[{'id': 'target', 'path': target_path}])
    assert cfg['base_url'] == 'https://example.com'
    assert cfg['color_scheme'] == 'dark'
    assert cfg['routes'] == [{'id': 'target', 'path': '/login/connect.html?scope=control#tokens-section'}]


def test_from_axe_preserves_contrast_measurements_and_rects():
    res = from_axe({
        'violations': [{
            'id': 'color-contrast',
            'impact': 'serious',
            'help': 'Elements must meet minimum color contrast ratio thresholds',
            'helpUrl': 'https://dequeuniversity.com/rules/axe/4.10/color-contrast',
            'nodes': [{
                'target': ['#cli-token-save'],
                'html': '<button id="cli-token-save">Save</button>',
                'failureSummary': 'Fix any of the following:\n  Element has insufficient color contrast of 2.6',
                'data': {'fgColor': '#ffffff', 'bgColor': '#5aa2ff', 'contrastRatio': 2.6, 'expectedContrastRatio': '4.5:1'},
                'rect': {'x': 10, 'y': 20, 'width': 120, 'height': 36},
            }],
        }],
    })
    assert len(res) == 1
    finding = res[0]
    assert finding['rule'] == 'TW-AXE-COLOR-CONTRAST'
    assert '2.6:1' in finding['message']
    assert 'fg=#ffffff' in finding['message']
    assert finding['rects'] == [{'x': 10, 'y': 20, 'width': 120, 'height': 36}]
    assert finding['details']['data']['contrastRatio'] == 2.6


def test_cli_run_merges_allow_origin_and_rejects_invalid_origin(tmp_path, monkeypatch):
    import json
    import testwins
    captured = {}

    async def fake_run(cfg, output):
        captured['cfg'] = cfg
        out = output / 'fake-run'
        out.mkdir(parents=True, exist_ok=True)
        (out / 'report.json').write_text(json.dumps({
            'schema': 'testwins.report/v1',
            'coverage': {'state': 'complete'},
            'summary': {'confirmed': 0, 'candidate': 0, 'suppressed': 0},
            'blocked_origins': ['https://blocked.example.com'],
            'gate': {'exit_code': 0},
        }), encoding='utf-8')
        return out

    monkeypatch.setattr('testwins.runner.run', fake_run)
    code = cli.main([
        'run', '--url', 'https://app.example.com/', '--matrix', 'chromium',
        '--allow-origin', 'https://api.example.com',
        '--allow-origin', 'https://api.example.com',
        '--output', str(tmp_path),
    ])
    assert code == 0
    assert captured['cfg']['allowed_origins'] == ['https://api.example.com']

    bad_code = cli.main([
        'run', '--url', 'https://app.example.com/', '--matrix', 'chromium',
        '--allow-origin', 'not-a-valid-origin',
        '--output', str(tmp_path),
    ])
    assert bad_code == 2


def test_cli_doctor_reports_runtime_version(capsys):
    import json
    import testwins
    code = cli.main(['doctor'])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload['package'] == 'testwins'
    assert payload['version'] == testwins.__version__


def test_guard_records_blocked_cross_origin_only(monkeypatch):
    import asyncio
    from testwins.runner import guard

    handlers = {}

    class FakeContext:
        async def route(self, pattern, fn):
            handlers['route'] = fn

    class FakeReq:
        def __init__(self, url):
            self.url = url

    class FakeRoute:
        def __init__(self, url):
            self.request = FakeReq(url)
            self.action = None

        async def continue_(self):
            self.action = 'continue'

        async def abort(self, reason):
            self.action = reason

    async def exercise():
        blocked = set()
        cfg = load(base_url='https://app.example.com', allowed_origins=[])
        await guard(FakeContext(), cfg, blocked)
        r_ok = FakeRoute('https://app.example.com/static/app.js')
        r_bad = FakeRoute('https://api.other.com/v1/secret?token=abc')
        await handlers['route'](r_ok)
        await handlers['route'](r_bad)
        return r_ok.action, r_bad.action, blocked

    ok_act, bad_act, blocked = asyncio.run(exercise())
    assert ok_act == 'continue'
    assert bad_act == 'blockedbyclient'
    assert blocked == {'https://api.other.com:443'}


def test_runner_axe_error_preserves_exception_details(tmp_path):
    import asyncio
    import json
    import testwins.runner as runner_mod
    from testwins.config import load

    monkeypatch_orig_pw = runner_mod.async_playwright
    monkeypatch_orig_launch = runner_mod.launch
    monkeypatch_orig_collect = runner_mod.collect
    monkeypatch_orig_settle = runner_mod.settle

    class FakeLocator:
        async def evaluate_all(self, *_a, **_k):
            return []

    class FakePage:
        def __init__(self):
            self.url = 'https://example.com/'
            self.viewport_size = {'width': 1440, 'height': 900}

        def set_default_timeout(self, _ms):
            pass

        def set_default_navigation_timeout(self, _ms):
            pass

        async def goto(self, *_a, **_k):
            pass

        async def evaluate(self, *_a, **_k):
            raise RuntimeError('EvalError: mocked axe failure')

        async def screenshot(self, **_k):
            import io
            from PIL import Image
            buf = io.BytesIO()
            Image.new('RGB', (100, 100), (0, 0, 0)).save(buf, format='PNG')
            return buf.getvalue()

        def locator(self, _sel):
            return FakeLocator()

    class FakeCtx:
        async def route(self, *_a):
            pass

        async def route_web_socket(self, *_a):
            pass

        async def new_cdp_session(self, _p):
            return None

        async def new_page(self):
            return FakePage()

        async def close(self):
            pass

    class FakeBrowser:
        version = '1.0'

        async def new_context(self, **_k):
            return FakeCtx()

    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def fake_launch(*_a, **_k):
        yield FakeBrowser(), 'playwright'

    @asynccontextmanager
    async def fake_pw():
        yield object()

    async def fake_collect(*_a, **_k):
        return {
            'html': '<html></html>',
            'links': [],
            'masks': [],
            'nodes': [],
            'texts': [],
            'graphics': [],
            'content_blocks': [],
            'alignments': [],
            'overlays': [],
            'sticky_regions': [],
            'truncated': False,
            'fontsStatus': 'loaded',
            'hasViewportMeta': True,
            'dpr': 1,
            'scroll': {'x': 0, 'y': 0},
            'document': {'width': 1440, 'height': 900},
            'viewport': {'width': 1440, 'height': 900},
            'visualViewport': {'width': 1440, 'height': 900},
            'layoutViewport': {'width': 1440, 'height': 900},
            'stability': {'layout': True, 'state': True, 'attempts': 1},
            'stable': True,
            'gaps': [],
            'scope': {'kind': 'root', 'coordinates': 'viewport-css'},
        }

    async def fake_settle(*_a, **_k):
        pass

    axe_file = tmp_path / 'fake_axe.js'
    axe_file.write_text('window.axe = {};', encoding='utf-8')
    cfg = load(base_url='https://example.com', matrix='chromium')
    cfg['devices'] = {'desktop': {'width': 1440, 'height': 900, 'dpr': 1, 'touch': False, 'mobile': False}}
    cfg['capture']['repeats'] = 1
    cfg['capture']['scroll_tiles'] = 1
    cfg['capture']['freeze_animations'] = False
    cfg['axe'] = {'enabled': True, 'required': True, 'path': str(axe_file)}
    runner_mod.async_playwright = fake_pw
    runner_mod.launch = fake_launch
    runner_mod.collect = fake_collect
    runner_mod.settle = fake_settle
    try:
        out_dir = asyncio.run(runner_mod.run(cfg, tmp_path / 'out'))
    finally:
        runner_mod.async_playwright = monkeypatch_orig_pw
        runner_mod.launch = monkeypatch_orig_launch
        runner_mod.collect = monkeypatch_orig_collect
        runner_mod.settle = monkeypatch_orig_settle

    report = json.loads((out_dir / 'report.json').read_text(encoding='utf-8'))
    snap = report['snapshots'][0]
    assert snap['axe'] == 'error'
    assert 'RuntimeError: EvalError: mocked axe failure' in snap['axe_error']
    gap = next(g for g in snap['gaps'] if g['kind'] == 'required_detector_failed')
    assert gap['exception_type'] == 'RuntimeError'
    assert 'mocked axe failure' in gap['detail']
