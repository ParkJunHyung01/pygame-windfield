from dataclasses import dataclass

@dataclass
class Player :
    # (x, y): player 왼쪽 상단 world 좌표
    x: float
    y: float
    # vx > 0: 오른쪽, "vy > 0: 아래"
    vx: float = 0.0
    vy: float = 0.0
    
    grounded: bool = True
    
    # player 설정
    width: int = 32
    height: int = 32
    mass: float = 1.0
    walk_force: float = 750 # 추진력
    
    ground_friction: float = 250.0 # 지면 마찰력의 최대값
    drag_coefficient: float = 4.0 # 선형 저항 계수 b
    gravity: float = 980.0 # 100px를 1m로 볼 때의 9.8m/s^2
    
    min_jump_speed: float = 250.0 # 아직 안정함 1 
    max_jump_speed: float =750.0 # 아직 안정함 2
    max_charge_time: float = 0.6 # 점프가 차징되는 최대 시간
    vx_plus: float = 550.0 # 점프 할 때 방향키에 따라 해당 수평 방향으로 수평 속도 추가
    charge_time: float | None = None # 0.0부터 점프 차징 시작
    charge_temp_vx: float = 0.0 # 차징 전 달려오는 방향의 속도 임시 저장
    
    last_walk_force: float = 0.0
    last_drag_force: float = 0.0
    last_friction_force: float = 0.0
    last_charge_hold_force: float = 0.0
    
    @property
    def charge_ratio(self) -> float : 
        if self.charge_time is None : 
            return 0.0
        return self.charge_time / self.max_charge_time # 점프가 얼마나 충전 되었는 지 
    
    def update(self, 
               dt: float,
               walk_direction: int,
               start_charge: bool,
               jump_held: bool,
               release_direction: int | None,
               air_vx: float,
               platforms: list[tuple[float, float, float]],
               world_left: float,
               world_right: float
               ) -> None :
        self.last_charge_hold_force = 0.0
        
        if start_charge and self.grounded and self.charge_time is None : # 충전을 시작했는가 && 땅에 붙어있는가 && charge_time이 None인가
            self.charge_time = 0.0
            self.charge_temp_vx = self.vx
        
        if release_direction is not None : # 수평 방향(-1 또는 1)으로 점프
            if self.grounded and self.charge_time is not None :
                speed_range = self.max_jump_speed - self.min_jump_speed
                self.vy = -(self.min_jump_speed + speed_range * self.charge_ratio)
                self.vx = self.charge_temp_vx
                
                if release_direction != 0 :
                    if self.vx * release_direction < 0 : # 반대 방향으로 움직이는 경우 vx = 0.0
                        self.vx = 0.0
                    self.vx += release_direction * self.vx_plus
                self.grounded = False # 발이 땅에서 떨어지면 walk_force와 friction을 받지 않음
                
            self.charge_time = None
        elif self.grounded and self.charge_time is not None : # 아직 충전 중
            self.charge_time = min(self.charge_time + dt, self.max_charge_time) 
            self.vx = 0.0 # 점프 충전 중에는 움직이지 않음
            self.last_walk_force = 0.0
            self.last_drag_force = self.drag_coefficient * air_vx
            self.last_friction_force = max(-self.ground_friction, min(self.ground_friction, -self.last_drag_force))
            self.last_charge_hold_force = -(self.last_drag_force + self.last_friction_force)  
            return  # 충전 중에는 위치를 이동시키지 않음
            
        old_x = self.x
        old_bottom = self.y + self.height
        
        # 캐릭터가 지면에 붙어있을 때만 walk_force 적용
        self.last_walk_force = walk_direction * self.walk_force if self.grounded else 0.0   
        
        # 선형 항력 모델 F_drag = b x (u - v), air_vx: 공기 속도, self.vx: Player 속도
        self.last_drag_force = self.drag_coefficient * (air_vx - self.vx)

        # 1) 수평 방향
        force_x = self.last_walk_force + self.last_drag_force
        self.vx += (force_x / self.mass) * dt

        self.last_friction_force = 0.0  
        if self.grounded : 
            vx_before_friction = self.vx  #걷는 힘과 항력만 적용한 수평 속도
            max_speed_change = self.ground_friction / self.mass * dt  #최대 마찰력으로 한 스텝 동안 줄일 수 있는 속도량
            if self.vx > 0.0 :
                self.vx = max(0.0, self.vx - max_speed_change)
            elif self.vx < 0.0 :
                self.vx = min(0.0, self.vx + max_speed_change)
            self.last_friction_force = self.mass * (self.vx - vx_before_friction) / dt
            
        self.x += self.vx * dt

        # 맵의 WIDTH를 벗어나지 못하게
        if self.x < world_left :
            self.x = world_left
            self.vx = max(0.0, self.vx)
        elif self.x + self.width > world_right :
            self.x = world_right - self.width
            self.vx = min(0.0, self.vx)

        if self.grounded :
            self.grounded = any(
                top == old_bottom and self.x < right and self.x + self.width > left
                for left, right, top in platforms
            )
            if not self.grounded :
                self.charge_time = None
        
        # 2) 수직 방향
        force_y = 0.0 if self.grounded else self.mass * self.gravity # 질량*가속도
        self.vy += (force_y / self.mass) * dt
        self.y += self.vy * dt

        new_bottom = self.y + self.height
        if new_bottom <= old_bottom :
            return

        landing_top = None
        for left, right, top in platforms :
            if not old_bottom <= top <= new_bottom :
                continue

            fraction = (top - old_bottom) / (new_bottom - old_bottom)
            crossing_x = old_x + (self.x - old_x) * fraction
            if crossing_x >= right or crossing_x + self.width <= left :
                continue

            if landing_top is None or top < landing_top :
                landing_top = top 

        if landing_top is not None :
            self.y = landing_top - self.height
            self.vy = 0.0
            self.grounded = True
            
            if jump_held : 
                self.charge_time = 0.0 
                self.charge_temp_vx = self.vx
                self.vx = 0.0
                
                
                