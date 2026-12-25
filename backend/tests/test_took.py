import math
from api.took import line_cells

#연속한 두 칸은 가로·세로로 최대 1칸 차이, 같은 칸이 두 번 나오지 않음
def assert_connected(cells):
    for (x0, y0), (x1, y1) in zip(cells, cells[1:]):
        assert max(abs(x1 - x0), abs(y1 - y0)) == 1
    assert len(cells) == len(set(cells))

def test_straight_lines():
    #오른쪽(0), 아래(pi/2), 왼쪽(pi), 위(-pi/2): 시작 칸 포함 5칸
    assert line_cells(5, 5, 0, 4, 20, 20) == [(5, 5), (6, 5), (7, 5), (8, 5), (9, 5)]
    #cos(pi/2)는 정확히 0이 아니지만 반올림으로 x가 그대로
    assert line_cells(5, 5, math.pi / 2, 4, 20, 20) == [(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)]
    assert line_cells(5, 5, math.pi, 4, 20, 20) == [(5, 5), (4, 5), (3, 5), (2, 5), (1, 5)]
    assert line_cells(5, 5, -math.pi / 2, 4, 20, 20) == [(5, 5), (5, 4), (5, 3), (5, 2), (5, 1)]

def test_slope_example():
    #설명 때 손으로 계산한 (0, 0) -> (5, 2)
    cells = line_cells(0, 0, math.atan2(2, 5), math.hypot(5, 2), 20, 20)
    assert cells == [(0, 0), (1, 0), (2, 1), (3, 1), (4, 2), (5, 2)]

def test_diagonal_counts_distance_not_cells():
    #45도로 거리 4 -> (2.83, 2.83) -> (3, 3), 칸은 4개
    assert line_cells(0, 0, math.pi / 4, 4, 20, 20) == [(0, 0), (1, 1), (2, 2), (3, 3)]

def test_all_directions_connected():
    #여러 각도에서 시작·끝이 맞고 끊기지 않음
    for i in range(16):
        angle = 2 * math.pi * i / 16
        cells = line_cells(10, 10, angle, 7, 30, 30)
        assert cells[0] == (10, 10)
        assert cells[-1] == (10 + round(7 * math.cos(angle)), 10 + round(7 * math.sin(angle)))
        assert_connected(cells)

def test_stops_at_edge():
    #오른쪽 벽: 그림 밖 칸은 넣지 않고 마지막 칸이 멈춘 곳
    assert line_cells(8, 5, 0, 4, 10, 10) == [(8, 5), (9, 5)]
    #위쪽 벽: x는 그대로인데 y만 밖으로 나가도 멈춤
    assert line_cells(2, 1, -math.pi / 2, 4, 10, 10) == [(2, 1), (2, 0)]
    #왼쪽 위 모서리로 대각선
    assert line_cells(1, 1, -3 * math.pi / 4, 5, 10, 10) == [(1, 1), (0, 0)]
    #이미 가장자리에서 바깥쪽으로 -> 시작 칸만
    assert line_cells(0, 3, math.pi, 4, 10, 10) == [(0, 3)]

def test_zero_or_tiny_length():
    assert line_cells(3, 3, 1.0, 0, 10, 10) == [(3, 3)]
    #반올림하면 제자리
    assert line_cells(3, 3, 1.0, 0.3, 10, 10) == [(3, 3)]

from api.took import find_target

def test_find_target_nearest_on_path():
    path = [(0, 0), (1, 0), (2, 0), (3, 0)]
    positions = {"A": {"x": 0, "y": 0}, "far": {"x": 3, "y": 0}, "near": {"x": 2, "y": 0}, "off": {"x": 1, "y": 1}}
    #경로 밖(off)은 무시, 가까운 칸의 사람이 맞음
    assert find_target(path, positions, "A") == "near"

def test_find_target_excludes_shooter_and_misses():
    path = [(0, 0), (1, 0)]
    assert find_target(path, {"A": {"x": 0, "y": 0}}, "A") is None
    assert find_target(path, {"A": {"x": 0, "y": 0}, "B": {"x": 5, "y": 5}}, "A") is None

def test_find_target_same_cell_first_joined():
    path = [(0, 0), (1, 0), (2, 0)]
    #같은 칸이면 positions에 먼저 들어간(먼저 입장한) 사람
    positions = {"A": {"x": 0, "y": 0}, "first": {"x": 2, "y": 0}, "second": {"x": 2, "y": 0}}
    assert find_target(path, positions, "A") == "first"
    #쏜 사람과 같은 칸에 있는 사람은 거리 0이라 가장 먼저 맞음
    positions = {"A": {"x": 0, "y": 0}, "B": {"x": 0, "y": 0}, "C": {"x": 1, "y": 0}}
    assert find_target(path, positions, "A") == "B"
