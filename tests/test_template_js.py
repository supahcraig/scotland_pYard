"""The page's inline JavaScript must at least parse, and the pure helpers it
defines are checked under node. Skipped when node is not installed."""
import json
import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODE = shutil.which('node')


def inline_script():
    html = (ROOT / 'templates' / 'index.html').read_text()
    body = max(re.findall(r'<script>(.*?)</script>', html, re.S), key=len)
    return re.sub(r'\{\{.*?\}\}', 'null', body)   # Jinja values become null


def extract_function(src, name):
    m = re.search(r'\n        function ' + name + r'\(.*?\n        \}\n', src, re.S)
    if not m:
        raise AssertionError(f'{name} not found in the inline script')
    return m.group(0)


@unittest.skipUnless(NODE, 'node not installed')
class TemplateJsTest(unittest.TestCase):
    def test_inline_script_parses(self):
        r = subprocess.run([NODE, '--check', '-'], input=inline_script(), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def tokens(self, text):
        js = (extract_function(inline_script(), 'mentionSpans')
              + "\nconst names=[{name:'Dad',color:'#111111'},{name:'Carlton Lassiter',color:'#222222'},{name:'Carl',color:'#333333'}];"
              + f"\nconsole.log(JSON.stringify(mentionSpans({json.dumps(text)}, names)));")
        r = subprocess.run([NODE, '-e', js], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_longest_name_wins_and_keeps_spaces(self):
        self.assertEqual(self.tokens('hey @Carlton Lassiter go'),
                         [{'text': 'hey ', 'color': None},
                          {'text': '@Carlton Lassiter', 'color': '#222222'},
                          {'text': ' go', 'color': None}])

    def test_case_insensitive(self):
        self.assertEqual(self.tokens('@dad?')[0], {'text': '@Dad', 'color': '#111111'})

    def test_unknown_mention_is_plain(self):
        self.assertEqual(self.tokens('@nobody hi'), [{'text': '@nobody hi', 'color': None}])

    def test_prefix_of_a_longer_name_is_not_a_match(self):
        # "@Carlx" is nobody, even though Carl is a prefix of it
        self.assertEqual(self.tokens('@Carlx')[0]['color'], None)
