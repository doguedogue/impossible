from __future__ import annotations

import math
from functools import lru_cache
from typing import Callable

BOARD_SIZE = 4
BOARD_CELLS = BOARD_SIZE * BOARD_SIZE
MAX_STEPS = 100
MAX_GRAPH_NODES = 120
Board = tuple[int, ...]
GOAL: Board = tuple(range(1, BOARD_CELLS)) + (0,)
START_BOARD: Board = (
    7, 8, 9, 10,
    6, 1, 2, 11,
    5, 4, 3, 12,
    0, 15, 14, 13,
)
GOALS: dict[str, Board] = {
    "horizontal": GOAL,
    "vertical": (
        1, 5, 9, 13,
        2, 6, 10, 14,
        3, 7, 11, 15,
        4, 8, 12, 0,
    ),
    "diagonal": (
        7, 11, 14, 0,
        4, 8, 12, 15,
        2, 5, 9, 13,
        1, 3, 6, 10,
    ),
    "caracol": (
        1, 2, 3, 4,
        12, 13, 14, 5,
        11, 0, 15, 6,
        10, 9, 8, 7,
    ),
    "espiral": START_BOARD,
    "imposible": (
        15, 14, 13, 12,
        11, 10, 9, 8,
        7, 6, 5, 4,
        3, 2, 1, 0,
    ),
}


def validate_board(board: object) -> Board:
    if not isinstance(board, (list, tuple)) or len(board) != BOARD_CELLS:
        raise ValueError(f"El tablero debe contener exactamente {BOARD_CELLS} valores.")
    if any(type(value) is not int for value in board):
        raise ValueError("Cada casilla debe ser un número entero.")
    if sorted(board) != list(range(BOARD_CELLS)):
        raise ValueError(f"El tablero debe contener los números del 0 al {BOARD_CELLS - 1}, sin repetir.")
    return tuple(board)


def inversion_parity(board: Board, goal: Board = GOAL) -> int:
    goal_order = {tile: index for index, tile in enumerate(value for value in goal if value)}
    tiles = [goal_order[tile] for tile in board if tile]
    inversions = sum(
        tiles[left] > tiles[right]
        for left in range(len(tiles))
        for right in range(left + 1, len(tiles))
    )
    if BOARD_SIZE % 2:
        return inversions % 2
    blank_row_from_bottom = BOARD_SIZE - board.index(0) // BOARD_SIZE
    return (inversions + blank_row_from_bottom) % 2


def is_solvable(start: Board, goal: Board = GOAL) -> bool:
    return inversion_parity(start, goal) == inversion_parity(goal, goal)


def manhattan_distance(board: Board, goal: Board = GOAL) -> int:
    size = math.isqrt(len(board))
    goal_positions = {tile: index for index, tile in enumerate(goal)}
    return sum(
        abs(index // size - goal_positions[tile] // size)
        + abs(index % size - goal_positions[tile] % size)
        for index, tile in enumerate(board)
        if tile
    )


@lru_cache(maxsize=65_536)
def _maximum_conflict_matching(adjacency: tuple[int, ...]) -> int:
    @lru_cache(maxsize=None)
    def match(remaining: int) -> int:
        if remaining == 0:
            return 0

        candidates = remaining
        vertex = 0
        degree = -1
        while candidates:
            bit = candidates & -candidates
            candidates -= bit
            current = bit.bit_length() - 1
            current_degree = (adjacency[current] & remaining).bit_count()
            if current_degree > degree:
                vertex = current
                degree = current_degree

        without_vertex = remaining & ~(1 << vertex)
        best = match(without_vertex)
        partners = adjacency[vertex] & without_vertex
        while partners:
            partner = partners & -partners
            partners -= partner
            best = max(best, 1 + match(without_vertex & ~partner))
        return best

    return match((1 << len(adjacency)) - 1)


def _linear_conflict_matching(board: Board, goal_positions: dict[int, int]) -> int:
    adjacency = [0] * len(board)

    for row in range(BOARD_SIZE):
        start = row * BOARD_SIZE
        for left in range(BOARD_SIZE):
            first = board[start + left]
            if not first or goal_positions[first] // BOARD_SIZE != row:
                continue
            for right in range(left + 1, BOARD_SIZE):
                second = board[start + right]
                if (
                    second
                    and goal_positions[second] // BOARD_SIZE == row
                    and goal_positions[first] % BOARD_SIZE > goal_positions[second] % BOARD_SIZE
                ):
                    adjacency[first] |= 1 << second
                    adjacency[second] |= 1 << first

    for column in range(BOARD_SIZE):
        for top in range(BOARD_SIZE):
            first = board[top * BOARD_SIZE + column]
            if not first or goal_positions[first] % BOARD_SIZE != column:
                continue
            for bottom in range(top + 1, BOARD_SIZE):
                second = board[bottom * BOARD_SIZE + column]
                if (
                    second
                    and goal_positions[second] % BOARD_SIZE == column
                    and goal_positions[first] // BOARD_SIZE > goal_positions[second] // BOARD_SIZE
                ):
                    adjacency[first] |= 1 << second
                    adjacency[second] |= 1 << first

    return _maximum_conflict_matching(tuple(adjacency))


def _neighbors(blank: int):
    row, column = divmod(blank, BOARD_SIZE)
    for next_row, next_column in (
        (row - 1, column),
        (row + 1, column),
        (row, column - 1),
        (row, column + 1),
    ):
        if 0 <= next_row < BOARD_SIZE and 0 <= next_column < BOARD_SIZE:
            yield next_row * BOARD_SIZE + next_column


def solve(
    initial: object,
    max_steps: int = 50,
    goal: object = GOAL,
    progress_callback: Callable[[dict], None] | None = None,
) -> dict:
    start = validate_board(initial)
    target = validate_board(goal)
    if type(max_steps) is not int or not 0 <= max_steps <= MAX_STEPS:
        raise ValueError(f"El límite debe ser un entero entre 0 y {MAX_STEPS}.")

    goal_positions = {tile: index for index, tile in enumerate(target)}

    @lru_cache(maxsize=262_144)
    def heuristic(board: Board) -> int:
        distance = sum(
            abs(index // BOARD_SIZE - goal_positions[tile] // BOARD_SIZE)
            + abs(index % BOARD_SIZE - goal_positions[tile] % BOARD_SIZE)
            for index, tile in enumerate(board)
            if tile
        )
        return distance + 2 * _linear_conflict_matching(board, goal_positions)

    graph_nodes = [{
        "id": 0,
        "parent": None,
        "g": 0,
        "h": heuristic(start),
        "board": list(start),
    }]
    graph_ids = {start: 0}
    path = [start]
    path_states = {start}
    state = list(start)
    expanded = 0
    current_depth = 0
    current_bound = heuristic(start)

    def report(
        status: str = "running",
        solution: list[Board] | None = None,
        bound: int = current_bound,
    ) -> dict:
        result = {
            "status": status,
            "path": [list(board) for board in solution] if solution is not None else [],
            "steps": len(solution) - 1 if solution else 0,
            "expanded": expanded,
            "frontier": current_depth,
            "depth": current_depth,
            "bound": bound,
            "nodes": [dict(node) for node in graph_nodes],
            "max_steps": max_steps,
        }
        if progress_callback:
            progress_callback(result)
        return result

    if not is_solvable(start, target):
        return report("unsolvable")
    if start == target:
        return report("solved", [start])

    threshold = heuristic(start)
    if threshold > max_steps:
        return report("limit_exceeded")

    while threshold <= max_steps:
        current_bound = threshold
        next_threshold = math.inf
        seen_depth: dict[Board, int] = {}

        def search(blank: int, depth: int, previous_blank: int) -> bool:
            nonlocal expanded, current_depth, next_threshold
            current_depth = depth
            board = tuple(state)
            score = depth + heuristic(board)
            if score > threshold:
                next_threshold = min(next_threshold, score)
                return False
            if board == target:
                return True

            if depth >= max_steps or seen_depth.get(board, max_steps + 1) <= depth:
                return False
            seen_depth[board] = depth
            expanded += 1

            if len(graph_nodes) < MAX_GRAPH_NODES and board not in graph_ids:
                parent_id = graph_ids.get(path[-2]) if len(path) > 1 else None
                graph_ids[board] = len(graph_nodes)
                graph_nodes.append({
                    "id": graph_ids[board],
                    "parent": parent_id,
                    "g": depth,
                    "h": heuristic(board),
                    "board": list(board),
                })

            if expanded % 5_000 == 0:
                report(bound=threshold)

            for next_blank in _neighbors(blank):
                if next_blank == previous_blank:
                    continue
                state[blank], state[next_blank] = state[next_blank], state[blank]
                neighbor = tuple(state)
                if neighbor not in path_states:
                    path.append(neighbor)
                    path_states.add(neighbor)
                    if search(next_blank, depth + 1, blank):
                        return True
                    path_states.remove(neighbor)
                    path.pop()
                state[blank], state[next_blank] = state[next_blank], state[blank]
            return False

        if search(start.index(0), 0, -1):
            return report("solved", path.copy(), threshold)
        threshold = next_threshold

    return report("limit_exceeded", bound=current_bound)
