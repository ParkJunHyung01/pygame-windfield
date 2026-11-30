import pygame   
from pathlib import Path
from physics import Player
from wind import PHASE_HEIGHT, Wind
from time import perf_counter

# 게임 기본 설정
WIDTH, HEIGHT = 1024, 768
MAP_HEIGHT = 3072 # 맵 최대 높이
SIDE_WIDTH = 128 # 양쪽 암흑 처리
WORLD_LEFT, WORLD_RIGHT = SIDE_WIDTH, WIDTH - SIDE_WIDTH
FLOOR_Y = MAP_HEIGHT - (HEIGHT - 700) # 맵의 밑 바닥
PHYSICS_DT = 1.0 / 120.0 # about 0.0083
WIND_SEED = 42
WIND_NAMES = ("weak", "medium", "strong")
FACING_NAMES = {-1: "left", 1: "right"}


ASSETS = Path(__file__).resolve().parent / "assets"

TORCH_ANCHORS = { # 횟불 위치
    1: ((134, 396), (634, 396)),
    2: ((134, 416), (634, 416)),
    3: ((134, 424), (634, 424)),
    4: ((134, 432), (634, 432)),
}
PLATFORM_X = [
    128, 407, 321, 604, 705, 537,                 # Phase 1
    482, 294, 180, 340, 575, 450, 678, 625, 234,  # Phase 2
    584, 599, 242, 230, 588, 239, 588,            # Phase 3
    226, 579, 215, 574,                           # Phase 4
]
PLATFORM_Y = [
    2944, 2826, 2744, 2600, 2503, 2391,
    2275, 2202, 2124, 2058, 2003, 1912, 1846, 1730, 1560,
    1436, 1372, 1250, 1186, 1047, 898, 760,
    606, 470, 319, 146,
]
PLATFORMS = [(WORLD_LEFT, WORLD_RIGHT, FLOOR_Y)] + [
    (left, left + 144, top)
    for left, top in zip(PLATFORM_X, PLATFORM_Y, strict=True)
] # 각 발판의 (왼쪽 x 좌표, 오른쪽 x 좌표, "윗면 y -> player가 밟을 곳")값 모두 저장

class Assets : # 에셋 불러오기
    def __init__(self) -> None :  # 배경, 캐릭터, 횃불, 바닥과 밧줄 에셋을 준비합니다.
        self.backgrounds = {
            phase: pygame.image.load(ASSETS / f"phase_{phase}.png").convert()
            for phase in TORCH_ANCHORS
        }
        for background in self.backgrounds.values() :
            background.set_alpha(128)
        self.character = {
            (pose, facing): load_scaled_sprite(f"{pose}-{name}.png", 2)
            for pose in ("stand", "move", "crouch")
            for facing, name in FACING_NAMES.items()
        }
        self.torches = {"calm": load_scaled_sprite("calm.png", 4)}
        for direction in FACING_NAMES.values() :
            for level in WIND_NAMES :
                key = f"{direction}-{level}"
                self.torches[key] = load_scaled_sprite(f"{key}.png", 4)

        floor_tile = pygame.image.load(ASSETS / "floor_tile.png").convert()
        self.platform = pygame.image.load(ASSETS / "platform.png").convert_alpha()
        playable_width = WORLD_RIGHT - WORLD_LEFT
        self.floor = tiled_surface(floor_tile, (playable_width, MAP_HEIGHT - FLOOR_Y)) 
        self.roof = tiled_surface(floor_tile, (playable_width, self.platform.get_height()))
        self.side_walls = make_side_walls()

        rope_end = pygame.image.load(ASSETS / "rope.png").convert_alpha()
        rope_width, rope_height = rope_end.get_size()
        extension = max(0, PLATFORMS[-1][2] - rope_height)
        self.rope = pygame.Surface((rope_width, extension + rope_height), pygame.SRCALPHA)
        for y in range(0, extension, 5) :
            self.rope.blit(rope_end, (0, y), (0, 0, rope_width, min(5, extension - y)))
        self.rope.blit(rope_end, (0, extension))
        self.rope_rect = self.rope.get_rect(midbottom=(WORLD_RIGHT - 76, PLATFORMS[-1][2]))
        self.rope_contact = rope_end.get_bounding_rect().move(self.rope_rect.x, PLATFORMS[-1][2] - rope_height)

def create_player() -> Player :  # 플레이어를 생성
    player = Player(x=float(WORLD_LEFT), y=0.0)
    player.y = FLOOR_Y - player.height
    return player

def read_direction() -> int :  # 방향키 입력을 -1, 0, 1로 반환
    keys = pygame.key.get_pressed()
    return int(keys[pygame.K_RIGHT]) - int(keys[pygame.K_LEFT]) # 왼쪽: -1, 오른쪽: +1, 정지 및 동시 입력: 0

def make_side_walls() -> tuple[pygame.Surface, pygame.Surface] :  # 화면 양옆에 그릴 음영 면을 만듭니다.
    left_wall = pygame.Surface((SIDE_WIDTH, HEIGHT)).convert()
    inner_color = (38, 45, 58)

    for x in range(SIDE_WIDTH):
        ratio = x / (SIDE_WIDTH - 1)
        color = tuple(round(channel * ratio) for channel in inner_color)
        pygame.draw.line(left_wall, color, (x, 0), (x, HEIGHT - 1))

    right_wall = pygame.transform.flip(left_wall, True, False)
    return left_wall, right_wall

def get_platform_index(player, previous_index) -> int :  # 현재 밟고 있는 platform의 번호를 반환
    if player.grounded :
        bottom = player.y + player.height
        for index, (left, right, top) in enumerate(PLATFORMS) :
            if bottom == top and player.x < right and player.x + player.width > left :
                return index
    return previous_index

def tiled_surface(tile: pygame.Surface, size: tuple[int, int]) -> pygame.Surface :  # 타일을 반복해 지정한 크기의 이미지 구성
    surface = pygame.Surface(size).convert()
    for y in range(0, size[1], tile.get_height()) : 
        for x in range(0, size[0], tile.get_width()) :
            surface.blit(tile, (x, y))
    return surface

def load_scaled_sprite(filename: str, scale: int) -> pygame.Surface :  # player asset 불러와서 확대(2배로 구성)
    sprite = pygame.image.load(ASSETS / filename).convert_alpha()
    return pygame.transform.scale_by(sprite, scale)

def torch_frame(wind: Wind, world_y: int, scene_time: float) -> str : # 풍향, 풍속에 맞는 횟불 그림 선택
    vx_air = wind.speed_at(world_y)
    if wind.stage == "Waiting" or vx_air == 0.0 : # 바람이 안불 떄
        return "calm"

    direction = "right" if vx_air > 0 else "left"
    if 0.12 <= scene_time % 0.32 < 0.20 : # 횟불이 움직이는 효과 
        if wind.grade == 0 :
            return "calm"
        return f"{direction}-{WIND_NAMES[wind.grade-1]}"
    return f"{direction}-{WIND_NAMES[wind.grade]}" 

def player_rect(player: Player) -> pygame.Rect :  # 플레이어의 월드 좌표와 충돌 크기로 사각형을 구성
    return pygame.Rect(round(player.x), round(player.y), player.width, player.height)

def player_sprite(visuals: Assets, player: Player, facing: int) -> pygame.Surface : # 구한 에셋 사용(골렘처럼 생겼음)
    if player.charge_time is not None :
        sprite = visuals.character["crouch", facing].copy()
        ratio = player.charge_ratio
        shade = 255 - round(155 * ratio)
        sprite.fill((255, shade, shade), special_flags=pygame.BLEND_RGB_MULT)
        sprite.fill((round(42 * ratio), 0, 0), special_flags=pygame.BLEND_RGB_ADD)
        return sprite
    
    pose = "move" if not player.grounded or abs(player.vx) >= 2.0 else "stand"
    return visuals.character[pose, facing]

def time_label(elapsed: float) -> str :  # 경과 시간 구성
    return f"총 플레이 시간 : {int(elapsed)}초"

def game_clear(screen, font, elapsed: float) -> None : # 게임 클리어 결과
    screen.fill((0, 0, 0)) # 검은 단색
    label = font.render(time_label(elapsed), True, (255, 255, 255))
    screen.blit(label, label.get_rect(center=screen.get_rect().center))

def render(screen, font, player, visuals, wind, facing, roof_reached, elapsed, scene_time) -> None :
    camera_y = player.y + player.height / 2 - HEIGHT * 0.55
    camera_y = round(max(0, min(camera_y, MAP_HEIGHT - HEIGHT)))
    screen.fill((24, 31, 40))

    for phase, background in visuals.backgrounds.items() :
        top = MAP_HEIGHT - phase * PHASE_HEIGHT
        if top + PHASE_HEIGHT <= camera_y or top >= camera_y + HEIGHT :
            continue
        screen.blit(background, (WORLD_LEFT, top - camera_y))
        for x, y in TORCH_ANCHORS[phase] :
            sprite = visuals.torches[torch_frame(wind, top + y, scene_time)]
            torch_x = WORLD_LEFT + x - sprite.get_width() // 2
            torch_y = top + y - 28 * 4 - camera_y
            screen.blit(sprite, (torch_x, torch_y))

    screen.blit(visuals.floor, (WORLD_LEFT, FLOOR_Y - camera_y))
    for left, _, top in PLATFORMS[1:-1] :
        screen.blit(visuals.platform, (left, top - camera_y))

    screen.blit(visuals.roof, (WORLD_LEFT, PLATFORMS[-1][2] - camera_y))
    screen.blit(visuals.rope, visuals.rope_rect.move(0, -camera_y)) 
    sprite = player_sprite(visuals, player, facing) 
    sprite_rect = sprite.get_rect(midbottom=player_rect(player).midbottom)
    screen.blit(sprite, sprite_rect.move(0, -camera_y))

    left_wall, right_wall = visuals.side_walls
    screen.blit(left_wall, (0, 0))
    screen.blit(right_wall, (WORLD_RIGHT, 0))
    
    pygame.display.flip()
        
def main() -> None :
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Jump Queen")
    
    font_path = pygame.font.match_font(("malgungothic", "notosanscjkkr", "nanumgothic", "applegothic"))
    font = pygame.font.Font(font_path, 18)
    result_font = pygame.font.Font(font_path, 36)
    clock = pygame.time.Clock()
    visuals = Assets()
    
    player = create_player()
    wind = Wind(MAP_HEIGHT, WIND_SEED)
    last_platform_index = 0 # 현재 밟고 있는 platform 번호 기록
    accumulated_time = 0.0
    start_charge = False # 충전을 시작했는가
    jump_held = False # 스페이스바를 누르고 있는 지
    release_direction = None # 스페이스바를 떼었을 때 방향 키를 눌렀는 가(-1, 0, 1)
    facing = 1 # 마지막으로 바라본 방향
    roof_reached = False # 꼭대기에 도착 했는가
    scene_time = 0.0
    started_at = perf_counter()
    rope_touched_at = None
    
    # Fixed Timestep Loop
    try :
        while True :
            frame_dt = min(clock.tick(60) / 1000.0, 0.05)
            now = perf_counter()

            for event in pygame.event.get():
                if event.type == pygame.QUIT :
                    return
                if roof_reached or rope_touched_at is not None :
                    continue
                if event.type == pygame.KEYDOWN :
                    if event.key == pygame.K_SPACE :
                        start_charge = True
                        jump_held = True
                if event.type == pygame.KEYUP and event.key == pygame.K_SPACE :
                    jump_held = False
                    release_direction = read_direction()

            if rope_touched_at is not None and now - rope_touched_at >= 2.0 :
                game_clear(screen, result_font, rope_touched_at - started_at)
                pygame.display.flip()
                continue

            ending = rope_touched_at is not None
            direction = 0 if ending else read_direction()
            scene_dt = frame_dt * (0.1 if ending else 1.0)
            accumulated_time += scene_dt
            scene_time += scene_dt

            while accumulated_time >= PHYSICS_DT:
                last_platform_index = get_platform_index(player, last_platform_index)
                next_index = last_platform_index + 1
                next_x = None
                if not roof_reached and next_index < len([*PLATFORMS[:-1], (WORLD_LEFT, WORLD_RIGHT, PLATFORMS[-1][2])]) :
                    left, right, _ = [*PLATFORMS[:-1], (WORLD_LEFT, WORLD_RIGHT, PLATFORMS[-1][2])][next_index]
                    next_x = (left + right) / 2

                player_x = player.x + player.width / 2
                player_y = player.y + player.height / 2
                wind.update(PHYSICS_DT, player_x, player_y, next_x)
                air_vx = 0.0 if roof_reached else wind.speed_at(player_y)

                if release_direction :
                    facing = release_direction
                elif player.grounded and direction :
                    facing = direction

                player.update(
                    dt = PHYSICS_DT,
                    walk_direction = direction,
                    start_charge = start_charge,
                    jump_held = jump_held,
                    release_direction = release_direction,
                    air_vx = air_vx,
                    platforms = [*PLATFORMS[:-1], (WORLD_LEFT, WORLD_RIGHT, PLATFORMS[-1][2])],
                    world_left = WORLD_LEFT,
                    world_right = WORLD_RIGHT
                )
                start_charge = False
                release_direction = None
                accumulated_time -= PHYSICS_DT

                if roof_reached or (player.grounded and player.y + player.height == PLATFORMS[-1][2]) :
                    roof_reached = True
                    player.y = PLATFORMS[-1][2] - player.height
                    player.vy = 0.0
                    player.grounded = True
                    player.charge_time = None
                    jump_held = False

                if rope_touched_at is None and roof_reached and player_rect(player).colliderect(visuals.rope_contact) :
                    rope_touched_at = perf_counter() 
                    jump_held = False
                    player.charge_time = None
                    accumulated_time = 0.0
                    break

            elapsed = (now if rope_touched_at is None else rope_touched_at) - started_at
            render(screen, font, player, visuals, wind, facing, roof_reached, elapsed, scene_time)
    
    finally :
        pygame.quit()
        
if __name__ == "__main__" :
    main()
    
    
