import math

class TookCoolTimeError(Exception):
    pass

def line_cells(x, y, angle, length, width, height)->list[tuple[int,int]]:
    #x, y 기준 종점 계산
    #angle(라디안)은 오른쪽이 0, 시계방향
    end_x = x + round(length * math.cos(angle))
    end_y = y + round(length * math.sin(angle))
    
    #브레젠험으로 선에 포함되는 칸 계산 후 반환
    dx = abs(end_x - x)
    dy = -abs(end_y - y)
    
    sx = -1 if end_x < x else 1
    sy = -1 if end_y < y else 1
    
    err_base = dx + dy
    positions = []
    
    while True:
        #종점 도달하면 종료
        positions.append((x,y))
        if(x == end_x and y == end_y):
            break
        
        #정수범위에서 계산하기 위함
        err = err_base * 2
        
        #x축 방향 이동 판정 (실제 기울기 < 중단점 기울기)면 이동
        if(err - dy >= 0):
            x += sx
            err_base += dy
        
        #y축 방향 이동 판정 (실제 기울기 > 중단점 기울기)면 이동
        if(err - dx <= 0):
            y += sy
            err_base += dx
        
        #이동 후 범위 벗어나면 종료
        if not(0 <= x < width and 0 <= y < height):
            break
    
    return positions

def find_target(path, positions, shooter_id) -> str | None:
    #path를 시전자부터 가까운 순으로 탐색
    for loc in path:
        #path위에 다른 사람 있으면 적중으로 판정
        for target_id, target_loc in positions.items():
            #시전자 본인은 제외
            if(target_id == shooter_id):
                continue
            if(loc == (target_loc["x"], target_loc["y"])):
                return target_id
    
    return None
        