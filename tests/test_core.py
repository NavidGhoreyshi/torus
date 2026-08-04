"""Core contract tests — these define the file-format behavior the Zig
port must reproduce."""

import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from torus.core import backlog
from torus.core.models import Project, TodoStatus
from torus.core.projects import relative_time

SAMPLE = """# My backlog

## Backlog
- [ ] Write PRD for inventory module (created: 2026-07-27)
- [x] Fix rezervman auth bug (created: 2026-07-20, completed: 2026-07-26)
- [-] Migrate scraper to Playwright (created: 2026-07-18, cancelled: 2026-07-25)

some trailing note
"""


class TestBacklog(unittest.TestCase):
    def test_parse_statuses_and_dates(self):
        bf = backlog.parse(SAMPLE)
        self.assertEqual(len(bf.items), 3)
        self.assertEqual(bf.items[0].status, TodoStatus.PENDING)
        self.assertEqual(bf.items[0].created, "2026-07-27")
        self.assertEqual(bf.items[1].status, TodoStatus.DONE)
        self.assertEqual(bf.items[1].completed, "2026-07-26")
        self.assertEqual(bf.items[2].status, TodoStatus.CANCELLED)
        self.assertEqual(bf.items[2].cancelled, "2026-07-25")

    def test_roundtrip_is_lossless(self):
        bf = backlog.parse(SAMPLE)
        self.assertEqual(backlog.render(bf), SAMPLE)

    def test_toggle_stamps_and_clears(self):
        bf = backlog.parse(SAMPLE)
        today = date.today().isoformat()
        backlog.toggle_item(bf, 0)
        self.assertEqual(bf.items[0].status, TodoStatus.DONE)
        self.assertEqual(bf.items[0].completed, today)
        backlog.toggle_item(bf, 0)  # back to pending
        self.assertEqual(bf.items[0].status, TodoStatus.PENDING)
        self.assertIsNone(bf.items[0].completed)

    def test_cancel(self):
        bf = backlog.parse(SAMPLE)
        backlog.cancel_item(bf, 0)
        self.assertEqual(bf.items[0].status, TodoStatus.CANCELLED)
        self.assertEqual(bf.items[0].cancelled, date.today().isoformat())

    def test_add_appends_after_last_item(self):
        bf = backlog.parse(SAMPLE)
        backlog.add_item(bf, "New task")
        self.assertEqual(bf.items[-1].text, "New task")
        rendered = backlog.render(bf)
        self.assertIn("- [ ] New task (created:", rendered)
        self.assertIn("some trailing note", rendered)


class TestRelativeTime(unittest.TestCase):
    NOW = 1_800_000_000.0

    def test_buckets(self):
        self.assertEqual(relative_time(self.NOW - 30, self.NOW), "just now")
        self.assertEqual(relative_time(self.NOW - 12 * 60, self.NOW), "12m ago")
        self.assertEqual(relative_time(self.NOW - 3 * 3600, self.NOW), "3h ago")
        self.assertEqual(relative_time(self.NOW - 2 * 86400, self.NOW), "2d ago")
        self.assertEqual(relative_time(self.NOW - 14 * 86400, self.NOW), "2w ago")
        self.assertEqual(relative_time(None, self.NOW), "")


class TestEnrich(unittest.TestCase):
    def test_missing_path(self):
        p = Project(name="ghost", path=Path("/nonexistent-xyz"))
        from torus.core.projects import enrich

        enrich(p)
        self.assertEqual(p.last_commit_msg, "(path missing)")

    def test_git_repo(self):
        p = Project(name="torus", path=Path(__file__).resolve().parent.parent)
        from torus.core.projects import enrich

        with mock.patch("torus.core.projects._git") as g:
            g.side_effect = lambda path, *a: {
                ("log", "-1", "--format=%s"): "fix auth refresh",
                ("log", "-1", "--format=%ct"): "1800000000",
                ("branch", "--show-current"): "main",
            }[tuple(a)]
            enrich(p)
        self.assertEqual(p.last_commit_msg, "fix auth refresh")
        self.assertEqual(p.last_commit_time, 1800000000.0)
        self.assertEqual(p.git_branch, "main")


class TestDetectProjects(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _mkrepo(self, name: str) -> Path:
        d = self.root / name
        (d / ".git").mkdir(parents=True)
        return d

    def test_detects_dirs_sorted_git_optional(self):
        from torus.core.projects import detect_projects

        self._mkrepo("beta")                      # git repo
        (self.root / "Alpha").mkdir()             # plain dir — still a project
        found = detect_projects(roots=[self.root])
        self.assertEqual([p.name for p in found], ["Alpha", "beta"])

    def test_skips_hidden_ignored_and_symlinks(self):
        import os

        from torus.core.projects import detect_projects

        self._mkrepo(".hidden")
        self._mkrepo("snap")
        self._mkrepo("Documents")
        target = self._mkrepo("real")
        os.symlink(target, self.root / "link")
        found = detect_projects(roots=[self.root])
        self.assertEqual([p.name for p in found], ["real"])

    def test_pinned_first_and_dedupes(self):
        from torus.core.projects import detect_projects

        repo = self._mkrepo("rezervman")
        self._mkrepo("rata")
        pinned = [Project(name="rez", path=repo)]
        found = detect_projects(roots=[self.root], pinned=pinned)
        self.assertEqual([p.name for p in found], ["rez", "rata"])

    def test_ignored_paths_are_excluded(self):
        from torus.core.projects import detect_projects

        hidden = self._mkrepo("hidden-project")
        visible = self._mkrepo("visible-project")
        found = detect_projects(roots=[self.root], ignored={hidden.resolve()})
        self.assertEqual([p.path for p in found], [visible])

    def test_ignored_string_paths_are_excluded(self):
        from torus.core import config

        hidden = self._mkrepo("hidden-string-project")
        visible = self._mkrepo("visible-string-project")
        with mock.patch.object(config, "PROJECTS_FILE", self.root / "projects.yaml"):
            config.PROJECTS_FILE.write_text("projects: []\n")
            found = config.load_projects(
                [str(self.root)],
                [str(hidden)],
            )
        self.assertEqual([p.path for p in found], [visible])

    def test_missing_root_ok(self):
        from torus.core.projects import detect_projects

        found = detect_projects(roots=[self.root / "nope"])
        self.assertEqual(found, [])


class TestTmuxctl(unittest.TestCase):
    def test_is_inside_tmux_true(self):
        with mock.patch.dict("os.environ", {"TMUX": "/tmp/tmux-123/default,12345,0"}):
            from torus.core.tmuxctl import is_inside_tmux
            self.assertTrue(is_inside_tmux())

    def test_is_inside_tmux_false(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            from torus.core.tmuxctl import is_inside_tmux
            self.assertFalse(is_inside_tmux())

    def test_current_session_name(self):
        with mock.patch.dict("os.environ", {"TMUX": "/tmp/tmux-123/default,main,0"}):
            from torus.core.tmuxctl import current_session_name
            self.assertEqual(current_session_name(), "main")

    def test_current_session_name_none(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            from torus.core.tmuxctl import current_session_name
            self.assertIsNone(current_session_name())

    def test_new_window_targets_configured_session(self):
        from torus.core import tmuxctl

        with mock.patch.object(
            tmuxctl,
            "_tmux",
            side_effect=["main\n", ""],
        ) as run_tmux:
            self.assertTrue(
                tmuxctl.new_window(
                    session="main",
                    name="demo:claude",
                    cwd="/tmp/demo",
                    command="claude",
                )
            )

        self.assertEqual(
            [item.args for item in run_tmux.call_args_list],
            [
                ("display-message", "-p", "#{session_name}"),
                ("new-window",
            "-d",
            "-t",
            "main:",
            "-n",
            "demo:claude",
            "-c",
            "/tmp/demo",
                "claude"),
            ],
        )

    def test_new_window_falls_back_to_attached_session(self):
        from torus.core import tmuxctl

        with mock.patch.object(
            tmuxctl,
            "_tmux",
            side_effect=[None, "workspace\n", "", ""],
        ) as run_tmux:
            self.assertTrue(
                tmuxctl.new_window(
                    session="main",
                    name="demo:hermes",
                    cwd="/tmp/demo",
                    command="hermes",
                )
            )

        self.assertEqual(
            [item.args for item in run_tmux.call_args_list],
            [
                ("display-message", "-p", "#{session_name}"),
                ("list-clients", "-F", "#{session_name}"),
                ("new-window", "-d", "-t", "workspace:", "-n", "demo:hermes", "-c", "/tmp/demo", "hermes"),
            ],
        )

    def test_list_windows_includes_switcher_metadata(self):
        from torus.core import tmuxctl

        raw = "@1|0|hub|/home/user|1800000000|0\n@2|1|qrl:hermes|/home/user/qrl|1800000100|1\n"
        with mock.patch.object(tmuxctl, "_tmux", return_value=raw) as run_tmux:
            windows = tmuxctl.list_windows("workspace")

        self.assertEqual(windows[1], {
            "id": "@2",
            "index": "1",
            "name": "qrl:hermes",
            "path": "/home/user/qrl",
            "activity": "1800000100",
            "active": "1",
        })
        run_tmux.assert_called_once_with(
            "list-windows",
            "-t",
            "workspace",
            "-F",
            "#{window_id}|#{window_index}|#{window_name}|#{pane_current_path}|#{window_activity}|#{window_active}",
        )

    def test_detect_agent_sessions_no_windows(self):
        with mock.patch("torus.core.tmuxctl.list_windows", return_value=[]):
            from torus.core.tmuxctl import detect_agent_sessions
            agents = detect_agent_sessions(session="test")
            self.assertEqual(agents, [])

    def test_detect_agent_sessions_filters_harnesses(self):
        windows = [
            {"id": "@1", "name": "hub", "path": "/home/user", "activity": "1800000000"},
            {"id": "@2", "name": "rezervman:opencode", "path": "/home/user/rezervman", "activity": "1800000100"},
            {"id": "@3", "name": "scraper:gapcode", "path": "/home/user/scraper", "activity": "1800000200"},
            {"id": "@4", "name": "notes:vim", "path": "/home/user", "activity": "1800000300"},
        ]
        with (
            mock.patch("torus.core.tmuxctl.list_windows", return_value=windows),
            mock.patch("torus.core.tmuxctl.current_session_name", return_value="test"),
        ):
            from torus.core.tmuxctl import detect_agent_sessions
            agents = detect_agent_sessions(session="test")
            self.assertEqual(len(agents), 2)
            self.assertEqual(agents[0].window_name, "rezervman:opencode")
            self.assertEqual(agents[0].harness_name, "opencode")
            self.assertEqual(agents[0].project_path, "/home/user/rezervman")
            self.assertEqual(agents[1].window_name, "scraper:gapcode")
            self.assertEqual(agents[1].harness_name, "gapcode")


if __name__ == "__main__":
    unittest.main()
