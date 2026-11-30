import random

PHASE_HEIGHT = 768
WIND_PHASE = (0.30, 0.40, 0.60, 1.00) # 1~4페이즈에서 기준 풍속이 전달되는 비율
WIND_SPEEDS = (55.0, 150.0, 260.0) # 약풍, 중풍, 강풍
WIND_NAMES = ("Weak", "Medium", "Strong")

class Wind:
    def __init__(self, map_height: int, seed: int | None = None) -> None:
        self.map_height = map_height
        self.random = random.Random(seed)
        self.stage = "Waiting"
        self.time_left = self.random.uniform(2.0, 3.0) # 2~3초의 대기 시간
        self.duration = self.time_left
        self.direction = 0  # 왼쪽: -1, 오른쪽: +1
        self.grade = 0

    def phase_at(self, y: float) -> int: # y=3072부터 768단위로 페이즈 번호(1, 2, 3, 4)를 반환
        y = max(0.0, min(y, self.map_height - 1))
        return 4 - int(y // PHASE_HEIGHT)

    def choose_strengh(self, player_x: float, player_y: float, next_x: float | None) -> None:
        if next_x is None or next_x == player_x:
            self.direction = self.random.choice((-1, 1))
        else:
            target_direction = 1 if next_x > player_x else -1 # 다음 platform이 player 기준 오른쪽에 있으면 1, 아니면 -1
            if self.random.random() < 0.7: # 70%의 확률로 다음 platform 방향으로 바람 방향 선택
                self.direction = target_direction
            else:
                self.direction = -target_direction

        height_ratio = 1.0 - player_y / self.map_height
        height_ratio = max(0.0, min(1.0, height_ratio))

        # y가 높을수록(0에 가까워질수록) Strong한 wind가 불 확률이 높음
        weak_weight = 3.0 - 2.0 * height_ratio
        medium_weight = 2.0
        strong_weight = 1.0 + 2.0 * height_ratio
        self.grade = self.random.choices(
            (0, 1, 2),
            weights=(weak_weight, medium_weight, strong_weight),
        )[0]

    def update(self, dt: float, player_x: float, player_y: float, next_x: float | None) -> None:
        self.time_left -= dt
        if self.time_left > 0.0:
            return

        if self.stage == "Waiting":
            self.stage = "Gusting"
            self.choose_strengh(player_x, player_y, next_x)
            self.duration = self.random.uniform(6.0, 8.0) # 6~8초동안 강풍 시작
        else:
            self.stage = "Waiting"
            self.duration = self.random.uniform(2.0, 3.0)

        self.time_left += self.duration

    def speed_at(self, y: float) -> float:
        if self.stage == "Waiting" : return 0.0
        
        ramp_time = 0.4 # 바람의 최고 속력까지 걸리는 시간
        elapsed = self.duration - self.time_left # 
        
        if elapsed < ramp_time :
            time_ratio = elapsed / ramp_time
        elif self.time_left < ramp_time :
            time_ratio = max(0.0, self.time_left / ramp_time)
        else :
            time_ratio = 1.0
        
        phase = self.phase_at(y)
        return self.direction * WIND_SPEEDS[self.grade] * WIND_PHASE[phase - 1] * time_ratio

    def grade_name(self) -> str:
        if self.stage == "Waiting":
            return "-"
        return WIND_NAMES[self.grade]
    
    
    