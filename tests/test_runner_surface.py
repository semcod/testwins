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
