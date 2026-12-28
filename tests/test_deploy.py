import os
import shutil
import subprocess
import unittest
from pathlib import Path

import app as appmod

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = ROOT / 'deploy'


class DebugSwitchTest(unittest.TestCase):
    """Debug (reloader + remote debugger) is opt-in. With it off the
    Werkzeug server is allowed to run without a terminal, as under systemd."""

    def test_debug_off_by_default_allows_the_dev_server(self):
        self.assertEqual(appmod.server_options({}), {'debug': False, 'allow_unsafe_werkzeug': True})

    def test_game_debug_turns_it_on(self):
        self.assertEqual(appmod.server_options({'GAME_DEBUG': '1'}), {'debug': True, 'allow_unsafe_werkzeug': False})
        self.assertEqual(appmod.server_options({'GAME_DEBUG': '0'})['debug'], False)


class ShareUrlOnPort80Test(unittest.TestCase):
    def test_the_default_http_port_is_left_off(self):
        self.assertEqual(appmod.share_urls(port=80, game_host='3.1.4.1'), ['http://3.1.4.1'])
        self.assertEqual(appmod.share_urls(port=5000, game_host='3.1.4.1'), ['http://3.1.4.1:5000'])
        self.assertEqual(appmod.share_urls(port=80, game_host='3.1.4.1:8080'), ['http://3.1.4.1:8080'])


class TerraformTest(unittest.TestCase):
    """The deploy folder: one locked-down instance, no SSH, a first-boot
    script that leaves the debugger off."""

    def test_user_data_is_valid_bash_and_sets_the_guardrails(self):
        script = DEPLOY / 'user_data.sh'
        self.assertTrue(script.exists(), 'deploy/user_data.sh')
        r = subprocess.run(['bash', '-n', str(script)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = script.read_text()
        self.assertIn('X-aws-ec2-metadata-token', text)                  # IMDSv2: wait for the elastic IP to land
        self.assertIn('GAME_HOST=${game_host}', text)                    # the share URLs name the elastic IP
        self.assertIn('AmbientCapabilities=CAP_NET_BIND_SERVICE', text)  # port 80 without root
        self.assertIn('Restart=always', text)
        self.assertIn('git checkout "${git_ref}"', text)
        self.assertIn('dnf-automatic', text)
        self.assertNotIn('GAME_DEBUG=1', text)

    def test_no_ssh_ingress_and_locked_down_instance(self):
        tf = '\n'.join(p.read_text() for p in DEPLOY.glob('*.tf'))
        self.assertNotIn('from_port   = 22', tf)
        self.assertNotIn('from_port = 22', tf)
        self.assertIn('http_tokens                 = "required"', tf)
        self.assertIn('cpu_credits = "standard"', tf)
        self.assertIn('AmazonSSMManagedInstanceCore', tf)
        self.assertNotIn('key_name', tf)

    def test_a_routine_apply_never_replaces_the_instance(self):
        # a newer Amazon Linux image or a reordered subnet list must not
        # rebuild the box under a running game; new images come via -replace
        main = (DEPLOY / 'main.tf').read_text()
        self.assertIn('ignore_changes = [ami]', main)
        self.assertIn('sort(data.aws_subnets.default.ids)[0]', main)

    def test_first_boot_refuses_a_ref_without_the_systemd_capable_server(self):
        text = (DEPLOY / 'user_data.sh').read_text()
        self.assertIn('grep -q server_options app.py', text)

    @unittest.skipUnless(shutil.which('terraform'), 'terraform not installed')
    def test_terraform_formats_and_validates(self):
        env = dict(os.environ, TF_IN_AUTOMATION='1')
        r = subprocess.run(['terraform', 'fmt', '-check', '-recursive'], cwd=DEPLOY, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, 'terraform fmt would change: ' + r.stdout + r.stderr)
        if not (DEPLOY / '.terraform').exists():
            r = subprocess.run(['terraform', 'init', '-backend=false', '-input=false'], cwd=DEPLOY, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run(['terraform', 'validate'], cwd=DEPLOY, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class ReadmeTest(unittest.TestCase):
    def test_the_aws_guide_covers_the_whole_run(self):
        text = (ROOT / 'docs' / 'deploy-aws.md').read_text()
        for phrase in ('aws sso login', 'terraform apply', 'redeploy.sh', 'power.sh', 'terraform destroy', 'alert_email'):
            self.assertIn(phrase, text)

    def test_the_readme_points_at_the_deeper_docs(self):
        text = (ROOT / 'README.md').read_text()
        for doc in ('docs/deploy-aws.md', 'docs/how-it-works.md', 'docs/themes.md'):
            self.assertIn(doc, text)
            self.assertTrue((ROOT / doc).exists(), doc)
        self.assertIn('/tv', text)
        self.assertNotIn('/table', text)


class DockerfileTest(unittest.TestCase):
    """The image must build on Linux, where file names are case-sensitive,
    and run the socket server the same way `python app.py` does."""

    def test_dockerfile_is_tracked_under_its_conventional_name(self):
        tracked = subprocess.run(['git', 'ls-files', 'Dockerfile', 'DOCKERFILE'], cwd=ROOT, capture_output=True, text=True).stdout.split()
        self.assertEqual(tracked, ['Dockerfile'])

    def test_dockerfile_runs_the_app_on_a_supported_image(self):
        text = (ROOT / 'Dockerfile').read_text()
        self.assertNotIn('buster', text)
        self.assertIn('"app.py"', text)
        self.assertNotIn('flask', text.split('CMD')[-1])
        self.assertIn('EXPOSE 5000', text)
        ignore = (ROOT / '.dockerignore').read_text()
        for line in ('venv', 'server.log', 'deploy', 'docs', 'tests', '.git'):
            self.assertIn(line, ignore)


class SocketLogTest(unittest.TestCase):
    """GAME_SOCKET_LOG=1 makes the server say why each connection closes."""

    def test_socket_options(self):
        self.assertEqual(appmod.socketio_options({}), {'ping_interval': 5, 'ping_timeout': 5, 'logger': False, 'engineio_logger': False})
        self.assertEqual(appmod.socketio_options({'GAME_SOCKET_LOG': '1'}),
                         {'ping_interval': 5, 'ping_timeout': 5, 'logger': True, 'engineio_logger': True})


class NothingLocalTest(unittest.TestCase):
    """What gets published is the game, not the machine it was written on."""

    def test_no_tracked_text_file_names_a_home_directory(self):
        files = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split('\n')
        hits = []
        for f in files:
            p = ROOT / f
            if not f or p.suffix in ('.png', '.jpg', '.jpeg', '.ttf', '.pdf', '.csv', '.min.js') or not p.is_file():
                continue
            try:
                text = p.read_text()
            except UnicodeDecodeError:
                continue
            if ('/' + 'Users/') in text or ('/' + 'home/') in text:
                hits.append(f)
        self.assertEqual(hits, [])

    def test_the_board_scan_is_not_shipped(self):
        self.assertFalse((ROOT / 'static' / 'images' / 'gameboard.png').exists())
