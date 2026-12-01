"""Kiểm thử ScoreManager; chạy từ thư mục gốc của repo:

python -m unittest discover -s tests -v

Cần cài pygame để import CodeTetris; các test không mở cửa sổ game.
"""

import unittest

from CodeTetris import ScoreManager


class ScoreManagerTests(unittest.TestCase):
    def test_default_game_starts_at_normal_difficulty(self):
        manager = ScoreManager()
        self.assertEqual(manager.difficulty, "NORMAL")
        self.assertEqual(manager.score, 0)
        self.assertEqual(manager.best_score, 0)
        self.assertEqual(manager.lines_cleared, 0)
        self.assertEqual(manager.drop_interval, 500)

    def test_initial_settings_for_each_difficulty(self):
        cases = (
            ("EASY", 700, 120, 25, 1.0),
            ("NORMAL", 500, 80, 35, 1.0),
            ("HARD", 300, 60, 45, 1.5),
        )
        for difficulty, interval, minimum, speedup, multiplier in cases:
            with self.subTest(difficulty=difficulty):
                manager = ScoreManager(difficulty)
                self.assertEqual(manager.difficulty, difficulty)
                self.assertEqual(manager.drop_interval, interval)
                self.assertEqual(manager.min_drop_interval, minimum)
                self.assertEqual(manager.speedup_per_line, speedup)
                self.assertEqual(manager.score_multiplier, multiplier)
                self.assertEqual(manager.score, 0)
                self.assertEqual(manager.best_score, 0)
                self.assertEqual(manager.lines_cleared, 0)

    def test_points_for_one_to_four_lines_at_each_difficulty(self):
        cases = (
            ("EASY", (100, 300, 500, 800)),
            ("NORMAL", (100, 300, 500, 800)),
            ("HARD", (150, 450, 750, 1200)),
        )
        for difficulty, points in cases:
            for lines, expected_score in enumerate(points, start=1):
                with self.subTest(difficulty=difficulty, lines=lines):
                    manager = ScoreManager(difficulty)
                    manager.add_lines(lines)
                    self.assertEqual(manager.score, expected_score)
                    self.assertEqual(manager.best_score, expected_score)
                    self.assertEqual(manager.lines_cleared, lines)

    def test_points_lines_and_speed_accumulate_across_clears(self):
        manager = ScoreManager("HARD")
        manager.add_lines(2)
        self.assertEqual(manager.score, 450)
        self.assertEqual(manager.drop_interval, 210)
        manager.add_lines(3)
        self.assertEqual(manager.score, 1200)
        self.assertEqual(manager.best_score, 1200)
        self.assertEqual(manager.lines_cleared, 5)
        self.assertEqual(manager.drop_interval, 75)

    def test_zero_lines_preserves_existing_state(self):
        for difficulty in ("EASY", "NORMAL", "HARD"):
            with self.subTest(difficulty=difficulty):
                manager = ScoreManager(difficulty)
                manager.add_lines(2)
                before = vars(manager).copy()
                manager.add_lines(0)
                self.assertEqual(vars(manager), before)

    def test_speed_floor_does_not_stop_points_or_line_count(self):
        cases = (("EASY", 120, 3800), ("NORMAL", 80, 3800), ("HARD", 60, 5700))
        for difficulty, minimum, final_score in cases:
            with self.subTest(difficulty=difficulty):
                manager = ScoreManager(difficulty)
                for _ in range(30):
                    manager.add_lines(1)
                    self.assertGreaterEqual(manager.drop_interval, minimum)
                self.assertEqual(manager.drop_interval, minimum)
                manager.add_lines(4)
                self.assertEqual(manager.drop_interval, minimum)
                self.assertEqual(manager.lines_cleared, 34)
                self.assertEqual(manager.score, final_score)
                self.assertEqual(manager.best_score, final_score)

    def test_reset_keeps_difficulty_and_best_score(self):
        manager = ScoreManager("HARD")
        manager.add_lines(4)
        manager.reset()
        self.assertEqual(manager.difficulty, "HARD")
        self.assertEqual(manager.score, 0)
        self.assertEqual(manager.lines_cleared, 0)
        self.assertEqual(manager.drop_interval, 300)
        self.assertEqual(manager.best_score, 1200)

    def test_best_score_changes_only_when_new_game_exceeds_record(self):
        manager = ScoreManager()
        manager.add_lines(4)
        manager.reset()
        manager.add_lines(1)
        self.assertEqual(manager.score, 100)
        self.assertEqual(manager.best_score, 800)
        manager.add_lines(4)
        self.assertEqual(manager.score, 900)
        self.assertEqual(manager.best_score, 900)

    def test_reset_can_change_difficulty_without_losing_record(self):
        cases = (
            ("EASY", 700, 120, 25, 1.0, 100, 675),
            ("NORMAL", 500, 80, 35, 1.0, 100, 465),
            ("HARD", 300, 60, 45, 1.5, 150, 255),
        )
        for difficulty, interval, minimum, speedup, multiplier, points, next_interval in cases:
            with self.subTest(difficulty=difficulty):
                manager = ScoreManager("HARD")
                manager.add_lines(4)
                manager.reset(difficulty)
                self.assertEqual(manager.difficulty, difficulty)
                self.assertEqual(manager.score, 0)
                self.assertEqual(manager.lines_cleared, 0)
                self.assertEqual(manager.best_score, 1200)
                self.assertEqual(manager.drop_interval, interval)
                self.assertEqual(manager.min_drop_interval, minimum)
                self.assertEqual(manager.speedup_per_line, speedup)
                self.assertEqual(manager.score_multiplier, multiplier)
                manager.add_lines(1)
                self.assertEqual(manager.score, points)
                self.assertEqual(manager.drop_interval, next_interval)
                self.assertEqual(manager.best_score, 1200)

    def test_instances_have_independent_state(self):
        first = ScoreManager("HARD")
        second = ScoreManager("EASY")
        first.add_lines(4)
        first.reset("NORMAL")
        self.assertEqual(second.difficulty, "EASY")
        self.assertEqual(second.score, 0)
        self.assertEqual(second.best_score, 0)
        self.assertEqual(second.lines_cleared, 0)
        self.assertEqual(second.drop_interval, 700)


if __name__ == "__main__":
    unittest.main()
