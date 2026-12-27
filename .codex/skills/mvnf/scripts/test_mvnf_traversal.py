from __future__ import annotations

import os
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import mvnf_install
from maven_workspace import MavenWorkspaceError, create_workspace_paths, validate_reused_workspace_trees


class TraversalTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.paths = create_workspace_paths(self.root, "check")
        self.build = self.paths.build_root

    def test_deep_sorted_walk_checks_every_branch_except_exact_exclusions(self) -> None:
        leaf = self.build.joinpath("a", *(["d"] * 150), "file")
        expected = [leaf, self.build / "a/z", self.build / "a-file", self.build / "z/again"]
        skipped = self.build / "skip"
        for file in (*expected, skipped / "file"):
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        limit = sys.getrecursionlimit()
        try:
            sys.setrecursionlimit(128)
            actual = [Path(file) for file in mvnf_install._files(self.build, frozenset({skipped}))]
        finally:
            sys.setrecursionlimit(limit)
        self.assertEqual(expected, actual)

    def test_walk_rechecks_directory_replaced_after_enumeration(self) -> None:
        first = self.build / "a"
        first.touch()
        second = self.build / "b"
        second.mkdir()
        walk = mvnf_install._files(self.build)
        self.assertEqual(first, Path(next(walk)))
        second.rmdir()
        second.symlink_to(self.paths.repository, target_is_directory=True)
        with self.assertRaises(OSError):
            list(walk)

    def test_workspace_validation_uses_directory_entries_for_regular_files(self) -> None:
        files = [self.build / f"Class{n}.class" for n in range(32)]
        for file in files:
            file.touch()
        with patch.object(os, "lstat", wraps=os.lstat) as reads:
            validate_reused_workspace_trees(self.paths)
        observed = {Path(call.args[0]) for call in reads.call_args_list}
        self.assertFalse(observed.intersection(files))

    def test_unreadable_subtree_cannot_pass_validation(self) -> None:
        nested = self.paths.repository / "nested"
        nested.mkdir()
        scan = os.scandir

        def inspect(path):
            if Path(path) == nested:
                raise PermissionError("unreadable")
            return scan(path)

        with patch.object(os, "scandir", side_effect=inspect):
            with self.assertRaises(MavenWorkspaceError):
                validate_reused_workspace_trees(self.paths)

    def test_workspace_checks_both_trees_and_never_follows_internal_links(self) -> None:
        for tree in (self.paths.repository, self.build):
            with self.subTest(tree=tree):
                nested = tree / "one/two"
                nested.mkdir(parents=True)
                (nested / "inside").symlink_to(tree, target_is_directory=True)
                validate_reused_workspace_trees(self.paths)
                for target in (self.root, self.root / "missing"):
                    link = nested / "outside"
                    link.symlink_to(target, target_is_directory=target.is_dir())
                    with self.assertRaises(MavenWorkspaceError):
                        validate_reused_workspace_trees(self.paths)
                    link.unlink()

    def test_rechecks_queued_directory_before_opening(self) -> None:
        queued = self.build / "queued"
        queued.mkdir()
        scan = os.scandir

        @contextmanager
        def switch(path):
            with scan(path) as entries:
                yield entries
            if Path(path) == self.build:
                queued.rmdir()
                queued.symlink_to(self.root, target_is_directory=True)

        with patch.object(os, "scandir", side_effect=switch):
            with self.assertRaises(MavenWorkspaceError):
                validate_reused_workspace_trees(self.paths)
