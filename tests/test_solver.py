import unittest

from puzzle.solver import (
    GOAL,
    GOALS,
    MAX_STEPS,
    START_BOARD,
    is_solvable,
    manhattan_distance,
    solve,
    validate_board,
)


class PuzzleSolverTests(unittest.TestCase):
    def test_solves_one_move_from_the_goal(self):
        board = [*range(1, 15), 0, 15]
        result = solve(board)

        self.assertEqual(result["status"], "solved")
        self.assertEqual(result["steps"], 1)
        self.assertEqual(result["path"][-1], list(GOAL))

    def test_solves_the_board_shown_in_the_reference_image(self):
        result = solve(START_BOARD, max_steps=50)

        self.assertEqual(result["status"], "solved")
        self.assertEqual(result["steps"], 49)
        self.assertEqual(result["path"][0], list(START_BOARD))
        self.assertEqual(result["path"][-1], list(GOAL))
        for current, following in zip(result["path"], result["path"][1:]):
            self.assertEqual(
                manhattan_distance(current, following),
                1,
            )

    def test_rejects_unsolvable_permutation_before_search(self):
        board = [2, 1, *range(3, 15), 15, 0]
        result = solve(board)

        self.assertEqual(result["status"], "unsolvable")
        self.assertEqual(result["expanded"], 0)

    def test_respects_step_limit(self):
        board = [*range(1, 15), 0, 15]
        result = solve(board, max_steps=0)

        self.assertEqual(result["status"], "limit_exceeded")
        self.assertEqual(result["path"], [])

    def test_accepts_configured_limit_of_100_steps(self):
        result = solve(GOAL, max_steps=100)

        self.assertEqual(result["status"], "solved")
        self.assertEqual(result["max_steps"], 100)

    def test_validates_board_values_and_maximum_limit(self):
        with self.assertRaises(ValueError):
            validate_board([*range(15), 14])
        with self.assertRaises(ValueError):
            solve(GOAL, max_steps=MAX_STEPS + 1)

    def test_goal_parity_and_image_board_heuristic(self):
        self.assertTrue(is_solvable(GOAL))
        self.assertTrue(is_solvable(START_BOARD))
        self.assertEqual(manhattan_distance(START_BOARD), 33)

    def test_available_goal_patterns_and_impossible_parity(self):
        self.assertEqual(
            set(GOALS),
            {"horizontal", "vertical", "diagonal", "caracol", "espiral", "imposible"},
        )
        for goal in GOALS.values():
            self.assertEqual(set(goal), set(range(16)))
        for name, goal in GOALS.items():
            self.assertEqual(is_solvable(START_BOARD, goal), name != "imposible")

    def test_solves_one_move_from_a_selected_goal(self):
        goal = GOALS["vertical"]
        board = list(goal)
        board[11], board[15] = board[15], board[11]

        result = solve(board, goal=goal)

        self.assertEqual(result["status"], "solved")
        self.assertEqual(result["steps"], 1)
        self.assertEqual(result["path"][-1], list(goal))

    def test_rejects_impossible_selected_goal_before_search(self):
        result = solve(START_BOARD, goal=GOALS["imposible"])

        self.assertEqual(result["status"], "unsolvable")
        self.assertEqual(result["expanded"], 0)


if __name__ == "__main__":
    unittest.main()
