"""Rendered evidence for empty CSS clip paths, including accessibility controls."""
from pathlib import Path
import os
import pytest
from playwright.sync_api import sync_playwright
from testwins.browser import find_chromium
from testwins.config import load
from testwins.detectors import detect

pytestmark = pytest.mark.browser
COLLECTOR = (Path(__file__).resolve().parents[1] / 'testwins/collector.js').read_text()
OPTIONS = dict(mask_selectors=[], max_elements=500, max_text_rects=1000,
               max_html_bytes=100000, alignment=[])

@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=find_chromium(),
                                     headless=True, args=['--no-sandbox'])
        yield browser
        browser.close()

@pytest.fixture
def page(browser):
    page = browser.new_page()
    page.set_content('''<style>
      .sr-only {position:absolute;width:1px;height:1px;overflow:hidden;white-space:nowrap}
    </style><span id="status" class="sr-only" role="status" aria-live="polite">Runtime online</span>
    <p id="visible">Visible content</p>''')
    yield page
    page.close()

def findings(snapshot):
    cfg = load()
    return detect(snapshot, cfg, cfg['devices']['desktop'])

@pytest.mark.parametrize('clip', [
    'inset(50%)', 'inset(0% 50%)', 'inset(100% 0% 0%)',
    'inset(0 75% 0 25%)', 'inset(60%)', 'inset(50% round 4px)',
    'inset(50%) content-box',
])
def test_empty_inset_does_not_turn_live_region_into_visual_defect(page, clip):
    page.locator('#status').evaluate('(el, clip) => el.style.clipPath = clip', clip)
    snapshot = page.evaluate(COLLECTOR, OPTIONS)
    assert '#status' not in {text['selector'] for text in snapshot['texts']}
    status = next(n for n in snapshot['nodes'] if n['selector'] == '#status')
    assert status['fullyClipped'] is True
    assert status['css']['clipPath'].startswith('inset(')
    assert not [f for f in findings(snapshot) if '#status' in f['selectors']]
    assert '#visible' in {text['selector'] for text in snapshot['texts']}
    assert page.get_by_role('status').get_attribute('aria-live') == 'polite'

@pytest.mark.parametrize('clip', ['none', 'inset(0%)', 'inset(49.999%)',
    'inset(calc(50% - 1px))', 'circle(50%)', 'polygon(0 0,100% 0,100% 100%,0 100%)'])
def test_role_class_and_partial_or_unknown_clip_do_not_suppress_overflow(page, clip):
    page.locator('#status').evaluate('(el, clip) => el.style.clipPath = clip', clip)
    snapshot = page.evaluate(COLLECTOR, OPTIONS)
    assert any(f['rule'] == 'TW-TEXT-CLIPPED' and '#status' in f['selectors'] for f in findings(snapshot))

@pytest.mark.parametrize('shadow', [False, True])
def test_empty_ancestor_clip_applies_to_descendants_across_shadow_root(page, shadow):
    page.locator('#status').evaluate('''(el, shadow) => {
      const root = shadow ? el.attachShadow({mode:'open'}) : el;
      root.innerHTML = '<span id="descendant">Still accessible text</span>';
      el.style.clipPath = 'inset(50%)';
    }''', shadow)
    snapshot = page.evaluate(COLLECTOR, OPTIONS)
    assert not [t for t in snapshot['texts'] if 'descendant' in t['selector']]
    assert any(n['fullyClipped'] for n in snapshot['nodes'] if 'descendant' in n['selector'])


def test_focused_clipped_control_remains_evidence_and_blocks_complete_observation(page):
    page.set_content('''<button id="control" style="clip-path:inset(50%)">Hidden action</button>''')
    page.locator('#control').focus()
    snapshot = page.evaluate(COLLECTOR, OPTIONS)
    control = next(n for n in snapshot['nodes'] if n['selector'] == '#control')
    assert control['interactive'] and control['focused'] and control['fullyClipped']
    assert any(g['kind'] == 'focused_clipped_control' and g['selector'] == '#control' for g in snapshot['gaps'])
    page.add_style_tag(content='#control:focus {clip-path:none !important}')
    visible = page.evaluate(COLLECTOR, OPTIONS)
    assert not next(n for n in visible['nodes'] if n['selector'] == '#control')['fullyClipped']
    assert '#control' in {t['selector'] for t in visible['texts']}
    assert not visible['gaps']


def test_direct_text_inside_scrollable_pre_in_overflow_hidden_pane_is_not_clipped(page):
    lines = "\\n".join(f"line-{i:02d}: standardized shell/hud output" for i in range(30))
    page.set_content(f'''<div id="pane" style="height:120px;overflow:hidden;display:flex;flex-direction:column">
      <pre id="terminal" style="margin:0;height:120px;overflow-y:auto">{lines}</pre>
    </div>''')
    snapshot = page.evaluate(COLLECTOR, OPTIONS)
    assert not [f for f in findings(snapshot) if f['rule'] == 'TW-TEXT-CLIPPED']


def test_direct_text_inside_scrollable_box_does_not_overlap_adjacent_sibling(page):
    long_cmd = "lockerless import --from browser --category llm,dns,domains --dry-run --base https://lockerless.com"
    lines = "\n".join(f"log-line-{i:02d}: rendered command output" for i in range(25))
    page.set_content(f'''<div style="width:420px;display:grid;grid-template-columns:180px auto;gap:12px;align-items:center">
      <code id="cmd" style="display:block;overflow-x:auto;white-space:nowrap;font-family:monospace">{long_cmd}</code>
      <button id="copy" type="button">Kopiuj</button>
    </div>
    <pre id="log" style="height:40px;overflow-y:auto;margin:0">{lines}</pre>
    <p id="below" style="margin:8px 0 0">Below footer</p>''')
    snapshot = page.evaluate(COLLECTOR, OPTIONS)
    detected = findings(snapshot)
    assert not [f for f in detected if f['rule'] in ('TW-TEXT-OVERLAP', 'TW-TEXT-CLIPPED')]
    cmd_node = next(n for n in snapshot['nodes'] if n['selector'] == '#cmd')
    cmd_texts = [t for t in snapshot['texts'] if t['selector'] == '#cmd']
    assert cmd_texts
    for t in cmd_texts:
        assert t['visibleRect']['x'] + t['visibleRect']['width'] <= cmd_node['rect']['x'] + cmd_node['rect']['width'] + 0.5
