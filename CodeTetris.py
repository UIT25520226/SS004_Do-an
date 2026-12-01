import random
import pygame
from Rotation.Rotation import rotateBlock


SHAPES = {
    "I": ["    ", "IIII", "    ", "    "],
    "O": ["    ", " OO ", " OO ", "    "],
    "T": ["    ", " T  ", "TTT ", "    "],
    "S": ["    ", " SS ", "SS  ", "    "],
    "Z": ["    ", "ZZ  ", " ZZ ", "    "],
    "J": ["    ", "J   ", "JJJ ", "    "],
    "L": ["    ", "  L ", "LLL ", "    "],
}

class Block:
    def __init__(self, kind, x=5, y=0):
        self.kind = kind                  # "I", "O", "T", "S", "Z", "J", "L"
        self.x = x                        # cột góc trái trên của ma trận 4x4
        self.y = y                        # hàng góc trái trên của ma trận 4x4
        self.shape = list(SHAPES[kind])   # copy để không sửa SHAPES gốc
    def cells(self):
        # trả về list (hàng, cột, ký tự) của các ô có khối, theo tọa độ trên board
        result = []
        for i in range(4):
            for j in range(4):
                if self.shape[i][j] != ' ':
                    result.append((self.y + i, self.x + j, self.shape[i][j]))
        return result
    def rotated(self):
        # trả về shape mới sau khi xoay phải 90 độ, không sửa self
        new = [[' '] * 4 for _ in range(4)]
        for i in range(4):
            for j in range(4):
                new[j][3 - i] = self.shape[i][j]
        return [''.join(row) for row in new]
    def rotate(self, board):
        # xoay nếu board cho phép, trả về True/False
        new_shape = self.rotated()
        if board.can_place(self, shape=new_shape):
            self.shape = new_shape
            return True
        return False


class Board:
    def __init__(self, w=15, h=20):
        self.w = w
        self.h = h
        # lưới có tường '#' ở viền, bên trong là ' ' (giống initBoard cũ)
        self.grid = [[' '] * w for _ in range(h)]
        for i in range(h):
            for j in range(w):
                if i == 0 or i == h - 1 or j == 0 or j == w - 1:
                    self.grid[i][j] = '#'

    def can_place(self, block, dx=0, dy=0, shape=None):
        # True nếu khối (dịch dx, dy, và dùng shape nếu có) không vướng tường hay ô đã đặt
        target_shape = shape if shape is not None else block.shape
        for i in range(4):
            for j in range(4):
                if target_shape[i][j] != ' ':
                    xt = block.x + j + dx
                    yt = block.y + i + dy
                    if not (1 <= xt < self.w - 1 and 0 <= yt < self.h - 1):
                        return False
                    if self.grid[yt][xt] != ' ':
                        return False
        return True

    def place(self, block):
        # ghi khối vào lưới khi chạm đáy
        for i in range(4):
            for j in range(4):
                if block.shape[i][j] != ' ':
                    self.grid[block.y + i][block.x + j] = block.shape[i][j]

    def clear_lines(self):
        # xóa các dòng đầy, trả về số dòng đã xóa
        removed = 0
        i = self.h - 2
        while i > 0:
            if all(self.grid[i][j] != ' ' for j in range(1, self.w - 1)):
                removed += 1
                for ii in range(i, 1, -1):
                    for jj in range(1, self.w - 1):
                        self.grid[ii][jj] = self.grid[ii - 1][jj]
                for jj in range(1, self.w - 1):
                    self.grid[1][jj] = ' '
                i += 1          # kiểm tra lại dòng này vì vừa có dòng mới dồn xuống
            i -= 1
        return removed


class PieceManager:
    PREVIEW_COUNT = 3

    def __init__(self):
        self.bag = []
        self.next_queue = []
        self.held_kind = None
        self.can_hold = True
        self.reset()

    def _refill_bag(self):
        # sinh túi 7 khối xáo trộn ngẫu nhiên (7-bag) để phân phối khối công bằng
        kinds = list(SHAPES.keys())
        random.shuffle(kinds)
        self.bag.extend(kinds)

    def _ensure_queue(self):
        while len(self.next_queue) < self.PREVIEW_COUNT + 1:
            if not self.bag:
                self._refill_bag()
            self.next_queue.append(self.bag.pop(0))

    def reset(self):
        # khởi tạo lại hàng đợi Next và xóa ô Hold khi bắt đầu ván mới
        self.bag = []
        self.next_queue = []
        self.held_kind = None
        self.can_hold = True
        self._ensure_queue()

    def pop_next(self):
        # lấy khối đầu tiên trong hàng đợi Next ra bàn chơi và bổ sung hàng đợi
        self._ensure_queue()
        kind = self.next_queue.pop(0)
        self._ensure_queue()
        return Block(kind)

    def peek_next(self, count=None):
        if count is None:
            count = self.PREVIEW_COUNT
        self._ensure_queue()
        return list(self.next_queue[:count])

    def unlock_hold(self):
        # mở khóa quyền Hold sau khi khối hiện tại đã cố định xuống bảng
        self.can_hold = True

    def hold(self, current_block, board):
        # cất khối đang rơi vào Hold Box hoặc hoán đổi với khối đang giữ (tối đa 1 lần/lượt)
        if current_block is None or not self.can_hold:
            return current_block, False

        self._ensure_queue()
        target_kind = self.held_kind if self.held_kind is not None else self.next_queue[0]
        candidate = Block(target_kind)
        if not board.can_place(candidate):
            return current_block, False

        if self.held_kind is None:
            self.held_kind = current_block.kind
            new_block = self.pop_next()
        else:
            self.held_kind = current_block.kind
            new_block = candidate

        self.can_hold = False
        return new_block, True


class ScoreManager:
    LINE_SCORES = {0: 0, 1: 100, 2: 300, 3: 500, 4: 800}
    DEFAULT_DROP_INTERVAL = 500
    MIN_DROP_INTERVAL = 80
    SPEEDUP_PER_LINE = 35

    DIFFICULTIES = {
        "EASY": {
            "drop_interval": 700,
            "min_interval": 120,
            "speedup": 25,
            "multiplier": 1.0,
        },
        "NORMAL": {
            "drop_interval": DEFAULT_DROP_INTERVAL,
            "min_interval": MIN_DROP_INTERVAL,
            "speedup": SPEEDUP_PER_LINE,
            "multiplier": 1.0,
        },
        "HARD": {
            "drop_interval": 300,
            "min_interval": 60,
            "speedup": 45,
            "multiplier": 1.5,
        },
    }
    DIFFICULTY_ORDER = ["EASY", "NORMAL", "HARD"]

    def __init__(self, difficulty="NORMAL"):
        self.best_score = 0
        self.difficulty = "NORMAL"
        self.score = 0
        self.lines_cleared = 0
        self.drop_interval = self.DEFAULT_DROP_INTERVAL
        self.min_drop_interval = self.MIN_DROP_INTERVAL
        self.speedup_per_line = self.SPEEDUP_PER_LINE
        self.score_multiplier = 1.0
        self.reset(difficulty)

    def reset(self, difficulty=None):
        # đặt lại điểm và tốc độ rơi cho ván mới nhưng giữ nguyên best_score
        if difficulty in self.DIFFICULTIES:
            self.difficulty = difficulty
        config = self.DIFFICULTIES[self.difficulty]
        self.score = 0
        self.lines_cleared = 0
        self.drop_interval = config["drop_interval"]
        self.min_drop_interval = config["min_interval"]
        self.speedup_per_line = config["speedup"]
        self.score_multiplier = config["multiplier"]

    def add_lines(self, lines):   # cộng điểm + tăng tốc
        if lines <= 0:
            return
        gained = int(self.LINE_SCORES.get(lines, 0) * self.score_multiplier)
        self.score += gained
        self.lines_cleared += lines
        if self.score > self.best_score:
            self.best_score = self.score
        self.drop_interval = max(
            self.min_drop_interval,
            self.drop_interval - self.speedup_per_line * lines
        )


class KeyBindings:
    ACTIONS = [
        ("MOVE_LEFT", "Move Left"),
        ("MOVE_RIGHT", "Move Right"),
        ("ROTATE", "Rotate 90 deg"),
        ("SOFT_DROP", "Soft Drop"),
        ("HARD_DROP", "Hard Drop"),
        ("HOLD", "Hold Piece"),
        ("PAUSE", "Pause Game"),
    ]

    DEFAULT_KEYS = {
        "MOVE_LEFT": pygame.K_a,
        "MOVE_RIGHT": pygame.K_d,
        "ROTATE": pygame.K_w,
        "SOFT_DROP": pygame.K_x,
        "HARD_DROP": pygame.K_SPACE,
        "HOLD": pygame.K_c,
        "PAUSE": pygame.K_p,
    }

    FALLBACK_KEYS = {
        "MOVE_LEFT": pygame.K_LEFT,
        "MOVE_RIGHT": pygame.K_RIGHT,
        "ROTATE": pygame.K_UP,
        "SOFT_DROP": pygame.K_DOWN,
        "HOLD": pygame.K_LSHIFT,
    }

    SPECIAL_NAMES = {
        pygame.K_SPACE: "SPACE",
        pygame.K_UP: "UP",
        pygame.K_DOWN: "DOWN",
        pygame.K_LEFT: "LEFT",
        pygame.K_RIGHT: "RIGHT",
        pygame.K_RETURN: "ENTER",
        pygame.K_KP_ENTER: "KP-ENTER",
        pygame.K_TAB: "TAB",
        pygame.K_BACKSPACE: "BKSP",
        pygame.K_LSHIFT: "L-SHIFT",
        pygame.K_RSHIFT: "R-SHIFT",
        pygame.K_LCTRL: "L-CTRL",
        pygame.K_RCTRL: "R-CTRL",
        pygame.K_LALT: "L-ALT",
        pygame.K_RALT: "R-ALT",
    }

    def __init__(self):
        self.bindings = dict(self.DEFAULT_KEYS)

    def reset_defaults(self):
        # khôi phục toàn bộ phím điều khiển về mặc định ban đầu
        self.bindings = dict(self.DEFAULT_KEYS)

    def get_key(self, action):
        return self.bindings[action]

    def get_action_label(self, action):
        for act_id, label in self.ACTIONS:
            if act_id == action:
                return label
        return action

    def get_secondary_hint(self, action):
        # trả về tên phím phụ (mũi tên hoặc ESC) nếu phím đó chưa bị gán cho hành động khác
        if action == "PAUSE":
            return "ESC"
        fallback = self.FALLBACK_KEYS.get(action)
        if fallback is not None and fallback not in self.bindings.values():
            return self.format_key(fallback)
        return None

    def set_key(self, action, new_key):
        # gán phím mới; nếu trùng với hành động khác thì tự động hoán đổi 2 phím
        if action not in self.bindings or new_key in (pygame.K_ESCAPE, pygame.K_UNKNOWN):
            return None

        old_key = self.bindings[action]
        if new_key == old_key:
            return None

        swapped_action = None
        for other_action, bound_key in self.bindings.items():
            if other_action != action and bound_key == new_key:
                self.bindings[other_action] = old_key
                swapped_action = other_action
                break

        self.bindings[action] = new_key
        return swapped_action

    def matches(self, action, event):
        if event.type != pygame.KEYDOWN:
            return False

        if action == "PAUSE" and event.key == pygame.K_ESCAPE:
            return True

        bound_key = self.bindings.get(action)
        if bound_key is not None:
            if event.key == bound_key:
                return True
            if pygame.K_a <= bound_key <= pygame.K_z:
                if event.unicode and event.unicode.lower() == chr(bound_key):
                    return True

        fallback = self.FALLBACK_KEYS.get(action)
        if fallback is not None and fallback not in self.bindings.values():
            if event.key == fallback:
                return True

        return False

    @classmethod
    def format_key(cls, key_code):
        if key_code in cls.SPECIAL_NAMES:
            return cls.SPECIAL_NAMES[key_code]
        raw = pygame.key.name(key_code).upper()
        if raw.startswith("[") and raw.endswith("]"):
            return f"NUM {raw[1:-1]}"
        return raw[:10]


class Renderer:

    CELL_SIZE = 30
    LEFT_PANEL_WIDTH = 165
    SIDEBAR_WIDTH = 165

    COLORS = {
        '#': (110, 110, 110),
        'I': (0, 240, 240),
        'O': (240, 240, 0),
        'T': (160, 0, 240),
        'S': (0, 240, 0),
        'Z': (240, 0, 0),
        'J': (0, 0, 240),
        'L': (240, 160, 0),
    }

    DIFFICULTY_COLORS = {
        "EASY": (80, 225, 130),
        "NORMAL": (70, 210, 255),
        "HARD": (255, 100, 100),
    }

    def __init__(self, board):
        # Renderer chi ve; Board va Block quan ly trang thai game.
        self.board_x = self.LEFT_PANEL_WIDTH
        self.board_width = board.w * self.CELL_SIZE
        self.board_height = board.h * self.CELL_SIZE
        self.screen = pygame.display.set_mode(
            (
                self.LEFT_PANEL_WIDTH + self.board_width + self.SIDEBAR_WIDTH,
                self.board_height,
            )
        )
        pygame.display.set_caption('Tetris OOP')
        self.title_font = pygame.font.SysFont('consolas', 25, bold=True)
        self.text_font = pygame.font.SysFont('consolas', 16, bold=True)
        self.value_font = pygame.font.SysFont('consolas', 21, bold=True)
        self.hint_font = pygame.font.SysFont('consolas', 13)

    def _draw_cell(self, row, col, kind):
        if kind == ' ':
            return
        color = self.COLORS[kind]
        rect = pygame.Rect(
            self.board_x + col * self.CELL_SIZE + 1,
            row * self.CELL_SIZE + 1,
            self.CELL_SIZE - 2,
            self.CELL_SIZE - 2,
        )
        pygame.draw.rect(self.screen, color, rect, border_radius=2)
        if kind != '#':
            light = tuple(min(255, value + 70) for value in color)
            pygame.draw.rect(self.screen, light, rect.inflate(-6, -6), 2, border_radius=2)

    def _draw_piece_preview(self, kind, box_rect, cell_size=22, dimmed=False):
        # căn giữa khối 4x4 theo khung bao thực tế của các ô khác khoảng trắng
        if not kind or kind not in SHAPES:
            return
        shape = SHAPES[kind]
        occupied = [
            (i, j)
            for i in range(4)
            for j in range(4)
            if shape[i][j] != ' '
        ]
        if not occupied:
            return

        min_r = min(r for r, _ in occupied)
        max_r = max(r for r, _ in occupied)
        min_c = min(c for _, c in occupied)
        max_c = max(c for _, c in occupied)

        piece_w = (max_c - min_c + 1) * cell_size
        piece_h = (max_r - min_r + 1) * cell_size
        origin_x = box_rect.centerx - piece_w // 2
        origin_y = box_rect.centery - piece_h // 2

        raw_color = self.COLORS[kind]
        color = tuple(max(45, v // 3) for v in raw_color) if dimmed else raw_color
        light = tuple(min(255, v + (25 if dimmed else 70)) for v in color)

        for r, c in occupied:
            rect = pygame.Rect(
                origin_x + (c - min_c) * cell_size + 1,
                origin_y + (r - min_r) * cell_size + 1,
                cell_size - 2,
                cell_size - 2,
            )
            pygame.draw.rect(self.screen, color, rect, border_radius=2)
            if cell_size >= 16:
                pygame.draw.rect(
                    self.screen, light, rect.inflate(-5, -5), 2, border_radius=2
                )

    def draw(
        self,
        board,
        block,
        score,
        best_score=0,
        lines_cleared=0,
        difficulty="NORMAL",
        keybindings=None,
        held_kind=None,
        can_hold=True,
        next_kinds=None,
        flip=True,
    ):
        self.screen.fill((10, 12, 20))

        # Ve cac o da co dinh va tuong o cot giua.
        for row, cells in enumerate(board.grid):
            for col, kind in enumerate(cells):
                self._draw_cell(row, col, kind)

        # Ve block dang roi rieng, khong ghi vao Board.grid.
        if block is not None:
            for row, col, kind in block.cells():
                if 0 <= row < board.h and 0 <= col < board.w:
                    self._draw_cell(row, col, kind)

        # ================= COT TRAI: HOLD BOX + THONG SO =================
        left_panel = pygame.Rect(0, 0, self.LEFT_PANEL_WIDTH, self.board_height)
        pygame.draw.rect(self.screen, (24, 29, 43), left_panel)
        lx = 16
        l_inner_w = self.LEFT_PANEL_WIDTH - 32

        self.screen.blit(
            self.text_font.render('HOLD', True, (155, 170, 197)), (lx, 24)
        )
        hold_key_name = (
            KeyBindings.format_key(keybindings.get_key("HOLD"))[:7]
            if keybindings is not None
            else "C"
        )
        hold_tag = self.hint_font.render(
            f"[{hold_key_name}]",
            True,
            (120, 225, 255) if can_hold else (105, 118, 145),
        )
        self.screen.blit(hold_tag, (lx + l_inner_w - hold_tag.get_width(), 26))

        hold_rect = pygame.Rect(lx, 48, l_inner_w, 102)
        hold_border = (82, 108, 158) if (held_kind and can_hold) else (48, 60, 90)
        pygame.draw.rect(self.screen, (13, 17, 28), hold_rect, border_radius=8)
        pygame.draw.rect(self.screen, hold_border, hold_rect, 1, border_radius=8)

        if held_kind is None:
            empty_surf = self.hint_font.render('EMPTY', True, (68, 80, 108))
            self.screen.blit(empty_surf, empty_surf.get_rect(center=hold_rect.center))
        elif not can_hold:
            self._draw_piece_preview(
                held_kind, hold_rect.move(0, -7), cell_size=20, dimmed=True
            )
            lock_surf = self.hint_font.render('LOCKED', True, (135, 145, 170))
            self.screen.blit(
                lock_surf,
                lock_surf.get_rect(center=(hold_rect.centerx, hold_rect.bottom - 12)),
            )
        else:
            self._draw_piece_preview(
                held_kind, hold_rect, cell_size=22, dimmed=False
            )

        pygame.draw.line(
            self.screen, (48, 58, 84), (lx, 168), (lx + l_inner_w, 168), 2
        )

        self.screen.blit(
            self.text_font.render('SCORE', True, (155, 170, 197)), (lx, 184)
        )
        self.screen.blit(
            self.title_font.render(str(score), True, (255, 225, 105)), (lx, 206)
        )

        self.screen.blit(
            self.text_font.render('BEST', True, (155, 170, 197)), (lx, 254)
        )
        self.screen.blit(
            self.value_font.render(str(max(score, best_score)), True, (120, 230, 255)),
            (lx, 276),
        )

        self.screen.blit(
            self.text_font.render('LINES', True, (155, 170, 197)), (lx, 322)
        )
        self.screen.blit(
            self.value_font.render(str(lines_cleared), True, (240, 242, 250)),
            (lx, 344),
        )

        self.screen.blit(
            self.text_font.render('MODE', True, (155, 170, 197)), (lx, 390)
        )
        mode_color = self.DIFFICULTY_COLORS.get(difficulty, (240, 242, 250))
        badge_rect = pygame.Rect(lx, 414, l_inner_w, 30)
        pygame.draw.rect(self.screen, (15, 19, 30), badge_rect, border_radius=6)
        pygame.draw.rect(self.screen, mode_color, badge_rect, 1, border_radius=6)
        mode_surf = self.text_font.render(difficulty, True, mode_color)
        self.screen.blit(mode_surf, mode_surf.get_rect(center=badge_rect.center))

        if keybindings is not None:
            p_key = KeyBindings.format_key(keybindings.get_key("PAUSE"))
            pause_label = f"{p_key}/ESC" if len(p_key) <= 3 else p_key[:7]
            drop_label = KeyBindings.format_key(keybindings.get_key("HARD_DROP"))[:7]
            hold_label = KeyBindings.format_key(keybindings.get_key("HOLD"))[:7]
        else:
            pause_label = "P/ESC"
            drop_label = "SPACE"
            hold_label = "C"

        self.screen.blit(
            self.hint_font.render(f"{hold_label:<7}: Hold", True, (130, 145, 175)),
            (lx, self.board_height - 76),
        )
        self.screen.blit(
            self.hint_font.render(f"{drop_label:<7}: Drop", True, (130, 145, 175)),
            (lx, self.board_height - 55),
        )
        self.screen.blit(
            self.hint_font.render(f"{pause_label:<7}: Pause", True, (130, 145, 175)),
            (lx, self.board_height - 34),
        )

        # ================= COT PHAI: TIEU DE + NEXT QUEUE =================
        rx_panel = self.board_x + self.board_width
        right_panel = pygame.Rect(
            rx_panel, 0, self.SIDEBAR_WIDTH, self.board_height
        )
        pygame.draw.rect(self.screen, (24, 29, 43), right_panel)
        rx = rx_panel + 16
        r_inner_w = self.SIDEBAR_WIDTH - 32
        r_center_x = rx_panel + self.SIDEBAR_WIDTH // 2

        title_surf = self.title_font.render('TETRIS', True, (240, 242, 250))
        self.screen.blit(title_surf, title_surf.get_rect(center=(r_center_x, 38)))
        pygame.draw.line(
            self.screen, (48, 58, 84), (rx, 66), (rx + r_inner_w, 66), 2
        )

        self.screen.blit(
            self.text_font.render('NEXT', True, (155, 170, 197)), (rx, 84)
        )

        next_box = pygame.Rect(rx, 108, r_inner_w, 336)
        pygame.draw.rect(self.screen, (13, 17, 28), next_box, border_radius=8)
        pygame.draw.rect(self.screen, (56, 72, 108), next_box, 1, border_radius=8)

        upcoming = list(next_kinds)[:3] if next_kinds else []

        slot0 = pygame.Rect(rx + 8, 118, r_inner_w - 16, 98)
        pygame.draw.rect(self.screen, (19, 25, 42), slot0, border_radius=6)
        pygame.draw.rect(self.screen, (86, 112, 165), slot0, 1, border_radius=6)
        if len(upcoming) >= 1:
            self._draw_piece_preview(upcoming[0], slot0, cell_size=22)

        pygame.draw.line(
            self.screen,
            (38, 48, 72),
            (rx + 14, 228),
            (rx + r_inner_w - 14, 228),
            1,
        )

        slot1 = pygame.Rect(rx + 8, 238, r_inner_w - 16, 90)
        if len(upcoming) >= 2:
            self._draw_piece_preview(upcoming[1], slot1, cell_size=19)

        pygame.draw.line(
            self.screen,
            (30, 38, 58),
            (rx + 22, 336),
            (rx + r_inner_w - 22, 336),
            1,
        )

        slot2 = pygame.Rect(rx + 8, 344, r_inner_w - 16, 90)
        if len(upcoming) >= 3:
            self._draw_piece_preview(upcoming[2], slot2, cell_size=19)

        bag_badge = pygame.Rect(rx, self.board_height - 54, r_inner_w, 28)
        pygame.draw.rect(self.screen, (15, 19, 30), bag_badge, border_radius=6)
        pygame.draw.rect(self.screen, (46, 58, 86), bag_badge, 1, border_radius=6)
        bag_surf = self.hint_font.render('7-BAG RANDOM', True, (118, 136, 170))
        self.screen.blit(bag_surf, bag_surf.get_rect(center=bag_badge.center))

        if flip:
            pygame.display.flip()


class Menu:
    MENU_ITEMS = {
        "MAIN": ["START", "DIFFICULTY", "CONTROLS", "QUIT"],
        "CONTROLS": [
            "REBIND:MOVE_LEFT",
            "REBIND:MOVE_RIGHT",
            "REBIND:ROTATE",
            "REBIND:SOFT_DROP",
            "REBIND:HARD_DROP",
            "REBIND:HOLD",
            "REBIND:PAUSE",
            "RESET_KEYS",
            "BACK",
        ],
        "PAUSED": ["RESUME", "CONTROLS", "RESTART", "MAIN_MENU", "QUIT"],
        "GAME_OVER": ["PLAY_AGAIN", "MAIN_MENU", "QUIT"],
    }

    LOGO_COLORS = [
        (240, 65, 65),    # T
        (240, 160, 0),    # E
        (240, 230, 40),   # T
        (50, 225, 90),    # R
        (0, 230, 240),    # I
        (185, 80, 255),   # S
    ]

    def __init__(self, screen, keybindings=None):
        self.screen = screen
        self.keybindings = keybindings if keybindings is not None else KeyBindings()
        self.width, self.height = screen.get_size()
        self.logo_font = pygame.font.SysFont('consolas', 54, bold=True)
        self.header_font = pygame.font.SysFont('consolas', 32, bold=True)
        self.section_font = pygame.font.SysFont('consolas', 26, bold=True)
        self.button_font = pygame.font.SysFont('consolas', 19, bold=True)
        self.body_font = pygame.font.SysFont('consolas', 16, bold=True)
        self.hint_font = pygame.font.SysFont('consolas', 14)

        self.selected_index = 0
        self.difficulty_index = ScoreManager.DIFFICULTY_ORDER.index("NORMAL")
        self.button_rects = []
        self.rebinding_action = None
        self.rebind_status = ""
        self.bg_pieces = [self._create_bg_piece(random_y=True) for _ in range(9)]

    @property
    def selected_difficulty(self):
        return ScoreManager.DIFFICULTY_ORDER[self.difficulty_index]

    def set_screen(self, menu_type):
        # đặt lại vị trí nút chọn và trạng thái chờ gán phím khi chuyển màn hình
        self.selected_index = 0
        self.button_rects = []
        self.rebinding_action = None
        self.rebind_status = ""

    def cycle_difficulty(self, step=1):
        count = len(ScoreManager.DIFFICULTY_ORDER)
        self.difficulty_index = (self.difficulty_index + step) % count
        return self.selected_difficulty

    def _create_bg_piece(self, random_y=False):
        kind = random.choice(list(SHAPES.keys()))
        start_y = (
            random.uniform(-self.height, self.height)
            if random_y
            else random.uniform(-130, -40)
        )
        return {
            "kind": kind,
            "shape": SHAPES[kind],
            "x": random.uniform(15, self.width - 105),
            "y": start_y,
            "speed": random.uniform(0.5, 1.35),
            "cell": random.choice([18, 22, 26]),
        }

    def update_background(self):
        # cập nhật vị trí các khối rơi trang trí phía sau menu chính
        for idx, piece in enumerate(self.bg_pieces):
            piece["y"] += piece["speed"]
            if piece["y"] > self.height + 20:
                self.bg_pieces[idx] = self._create_bg_piece(random_y=False)

    def _draw_background(self):
        self.screen.fill((10, 12, 20))

        # Lưới nền chìm đồng bộ với bàn chơi Tetris
        grid_color = (16, 20, 32)
        for gx in range(0, self.width, 30):
            pygame.draw.line(self.screen, grid_color, (gx, 0), (gx, self.height))
        for gy in range(0, self.height, 30):
            pygame.draw.line(self.screen, grid_color, (0, gy), (self.width, gy))

        # Các khối Tetromino rơi chậm làm nền mờ
        for piece in self.bg_pieces:
            base = Renderer.COLORS[piece["kind"]]
            fill = tuple(max(16, v // 5) for v in base)
            border = tuple(max(26, v // 3) for v in base)
            cell = piece["cell"]
            for i in range(4):
                for j in range(4):
                    if piece["shape"][i][j] != ' ':
                        rect = pygame.Rect(
                            int(piece["x"] + j * cell),
                            int(piece["y"] + i * cell),
                            cell - 2,
                            cell - 2,
                        )
                        pygame.draw.rect(self.screen, fill, rect, border_radius=3)
                        pygame.draw.rect(self.screen, border, rect, 1, border_radius=3)

    def _draw_logo(self, center_y):
        letters = "TETRIS"
        spacing = 8
        surfaces = [
            (
                self.logo_font.render(ch, True, self.LOGO_COLORS[idx]),
                self.logo_font.render(ch, True, (5, 7, 14)),
            )
            for idx, ch in enumerate(letters)
        ]
        total_w = sum(s[0].get_width() for s in surfaces) + spacing * (len(letters) - 1)
        cur_x = (self.width - total_w) // 2
        for fg, shadow in surfaces:
            rect = fg.get_rect(midtop=(cur_x + fg.get_width() // 2, center_y))
            self.screen.blit(shadow, rect.move(3, 4))
            self.screen.blit(fg, rect)
            cur_x += fg.get_width() + spacing

    def _draw_buttons(
        self,
        button_specs,
        start_y,
        btn_width=290,
        btn_height=48,
        gap=60,
        center_x=None,
    ):
        if center_x is None:
            center_x = self.width // 2
        self.button_rects = []
        for idx, (action, label, accent) in enumerate(button_specs):
            is_selected = idx == self.selected_index
            rect = pygame.Rect(
                center_x - btn_width // 2,
                start_y + idx * gap,
                btn_width,
                btn_height,
            )
            bg_color = (34, 43, 66) if is_selected else (22, 27, 42)
            border_color = accent if is_selected else (54, 66, 96)
            text_color = accent if is_selected else (225, 230, 245)

            pygame.draw.rect(self.screen, bg_color, rect, border_radius=8)
            pygame.draw.rect(
                self.screen, border_color, rect, 2 if is_selected else 1, border_radius=8
            )

            if is_selected:
                bar = pygame.Rect(rect.left + 6, rect.top + 10, 4, rect.height - 20)
                pygame.draw.rect(self.screen, accent, bar, border_radius=2)

            text_surf = self.button_font.render(label, True, text_color)
            self.screen.blit(text_surf, text_surf.get_rect(center=rect.center))
            self.button_rects.append((rect, action))

    def draw_main_menu(self, best_score=0):
        self._draw_background()
        self._draw_logo(62)

        subtitle = self.body_font.render(
            "OOP ARCADE EDITION", True, (150, 168, 200)
        )
        self.screen.blit(
            subtitle, subtitle.get_rect(center=(self.width // 2, 136))
        )

        best_badge = pygame.Rect((self.width - 220) // 2, 158, 220, 32)
        pygame.draw.rect(self.screen, (18, 23, 36), best_badge, border_radius=16)
        pygame.draw.rect(self.screen, (70, 86, 122), best_badge, 1, border_radius=16)
        best_text = self.body_font.render(
            f"BEST SCORE: {best_score}", True, (255, 225, 105)
        )
        self.screen.blit(best_text, best_text.get_rect(center=best_badge.center))

        diff = self.selected_difficulty
        diff_color = Renderer.DIFFICULTY_COLORS.get(diff, (70, 210, 255))
        specs = [
            ("START", "START GAME", (255, 225, 105)),
            ("DIFFICULTY", f"MODE: < {diff} >", diff_color),
            ("CONTROLS", "CONTROLS", (120, 220, 255)),
            ("QUIT", "QUIT", (255, 105, 105)),
        ]
        self._draw_buttons(specs, start_y=214, btn_width=300, btn_height=50, gap=64)

        hint = self.hint_font.render(
            "Up/Down or Mouse: Navigate  |  Enter/Click: Select",
            True,
            (125, 140, 170),
        )
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, 560)))
        pygame.display.flip()

    def draw_controls(self):
        self._draw_background()
        self.button_rects = []

        card_w = min(550, self.width - 80)
        card = pygame.Rect((self.width - card_w) // 2, 24, card_w, 470)
        pygame.draw.rect(self.screen, (20, 25, 39), card, border_radius=12)
        pygame.draw.rect(self.screen, (68, 84, 122), card, 2, border_radius=12)

        title = self.section_font.render("CONTROLS & KEYBINDS", True, (255, 225, 105))
        self.screen.blit(title, title.get_rect(center=(self.width // 2, 56)))

        if self.rebinding_action is not None:
            lbl = self.keybindings.get_action_label(self.rebinding_action)
            status_msg = f"Press new key for {lbl}... (ESC to cancel)"
            status_color = (255, 225, 105)
        elif self.rebind_status:
            status_msg = self.rebind_status
            status_color = (95, 230, 150)
        else:
            status_msg = "Click a control or press Enter to rebind"
            status_color = (145, 162, 195)

        status_surf = self.hint_font.render(status_msg, True, status_color)
        self.screen.blit(status_surf, status_surf.get_rect(center=(self.width // 2, 88)))

        pygame.draw.line(
            self.screen, (48, 60, 90), (card.left + 26, 106), (card.right - 26, 106), 1
        )

        for idx, (action_id, desc) in enumerate(KeyBindings.ACTIONS):
            ry = 118 + idx * 51
            row_rect = pygame.Rect(card.left + 24, ry, card.width - 48, 42)
            is_selected = idx == self.selected_index
            is_waiting = self.rebinding_action == action_id

            if is_waiting:
                row_bg = (48, 42, 22)
                row_border = (255, 225, 105)
                border_w = 2
            elif is_selected:
                row_bg = (30, 39, 62)
                row_border = (120, 220, 255)
                border_w = 2
            else:
                row_bg = (15, 19, 31)
                row_border = (46, 58, 86)
                border_w = 1

            pygame.draw.rect(self.screen, row_bg, row_rect, border_radius=8)
            pygame.draw.rect(self.screen, row_border, row_rect, border_w, border_radius=8)

            if is_selected and not is_waiting:
                bar = pygame.Rect(row_rect.left + 6, row_rect.top + 8, 4, row_rect.height - 16)
                pygame.draw.rect(self.screen, (120, 220, 255), bar, border_radius=2)

            desc_surf = self.body_font.render(desc, True, (232, 238, 248))
            desc_y = row_rect.centery - desc_surf.get_height() // 2
            self.screen.blit(desc_surf, (row_rect.left + 18, desc_y))

            alt_hint = self.keybindings.get_secondary_hint(action_id)
            if alt_hint:
                alt_surf = self.hint_font.render(f"(+{alt_hint})", True, (118, 136, 170))
                alt_y = row_rect.centery - alt_surf.get_height() // 2
                self.screen.blit(
                    alt_surf, (row_rect.left + 26 + desc_surf.get_width(), alt_y)
                )

            badge_rect = pygame.Rect(row_rect.right - 156, row_rect.top + 6, 142, 30)
            if is_waiting:
                badge_bg = (68, 56, 20)
                badge_border = (255, 225, 105)
                key_label = "PRESS KEY..."
                key_color = (255, 225, 105)
            else:
                badge_bg = (11, 15, 25)
                badge_border = (90, 116, 168) if is_selected else (62, 78, 115)
                key_label = KeyBindings.format_key(self.keybindings.get_key(action_id))
                key_color = (255, 225, 105) if is_selected else (120, 225, 255)

            pygame.draw.rect(self.screen, badge_bg, badge_rect, border_radius=6)
            pygame.draw.rect(self.screen, badge_border, badge_rect, 1, border_radius=6)
            key_surf = self.body_font.render(key_label, True, key_color)
            self.screen.blit(key_surf, key_surf.get_rect(center=badge_rect.center))

            self.button_rects.append((row_rect, f"REBIND:{action_id}"))

        reset_idx = len(KeyBindings.ACTIONS)
        back_idx = reset_idx + 1
        btn_w = 225
        btn_gap = 40
        left_bx = self.width // 2 - btn_w - btn_gap // 2
        right_bx = self.width // 2 + btn_gap // 2
        bottom_buttons = [
            (reset_idx, "RESET_KEYS", "RESET DEFAULTS", (255, 165, 85), left_bx),
            (back_idx, "BACK", "BACK", (255, 225, 105), right_bx),
        ]
        for idx, action, label, accent, bx in bottom_buttons:
            is_selected = idx == self.selected_index and self.rebinding_action is None
            rect = pygame.Rect(bx, 510, btn_w, 46)
            bg_color = (34, 43, 66) if is_selected else (22, 27, 42)
            border_color = accent if is_selected else (54, 66, 96)
            text_color = accent if is_selected else (225, 230, 245)

            pygame.draw.rect(self.screen, bg_color, rect, border_radius=8)
            pygame.draw.rect(
                self.screen, border_color, rect, 2 if is_selected else 1, border_radius=8
            )
            if is_selected:
                bar = pygame.Rect(rect.left + 6, rect.top + 10, 4, rect.height - 20)
                pygame.draw.rect(self.screen, accent, bar, border_radius=2)

            btn_surf = self.button_font.render(label, True, text_color)
            self.screen.blit(btn_surf, btn_surf.get_rect(center=rect.center))
            self.button_rects.append((rect, action))

        footer = self.hint_font.render(
            "ESC: Back / Cancel  |  Duplicate keys swap automatically",
            True,
            (120, 136, 168),
        )
        self.screen.blit(footer, footer.get_rect(center=(self.width // 2, 576)))
        pygame.display.flip()

    def _board_center_x(self):
        board_w = self.width - Renderer.LEFT_PANEL_WIDTH - Renderer.SIDEBAR_WIDTH
        return Renderer.LEFT_PANEL_WIDTH + board_w // 2

    def _draw_overlay(self, board_alpha=195, sidebar_alpha=110):
        left_w = Renderer.LEFT_PANEL_WIDTH
        right_w = Renderer.SIDEBAR_WIDTH
        board_w = self.width - left_w - right_w

        left_overlay = pygame.Surface((left_w, self.height), pygame.SRCALPHA)
        left_overlay.fill((8, 10, 18, sidebar_alpha))
        self.screen.blit(left_overlay, (0, 0))

        board_overlay = pygame.Surface((board_w, self.height), pygame.SRCALPHA)
        board_overlay.fill((8, 10, 18, board_alpha))
        self.screen.blit(board_overlay, (left_w, 0))

        right_overlay = pygame.Surface((right_w, self.height), pygame.SRCALPHA)
        right_overlay.fill((8, 10, 18, sidebar_alpha))
        self.screen.blit(right_overlay, (left_w + board_w, 0))

    def draw_pause_menu(self, difficulty="NORMAL"):
        self._draw_overlay(board_alpha=190, sidebar_alpha=105)
        center_x = self._board_center_x()

        card = pygame.Rect(center_x - 168, 72, 336, 456)
        pygame.draw.rect(self.screen, (20, 25, 40), card, border_radius=12)
        pygame.draw.rect(self.screen, (82, 102, 148), card, 2, border_radius=12)

        title = self.header_font.render("PAUSED", True, (255, 225, 105))
        self.screen.blit(title, title.get_rect(center=(center_x, 114)))

        mode_color = Renderer.DIFFICULTY_COLORS.get(difficulty, (155, 170, 197))
        subtitle = self.body_font.render(f"MODE: {difficulty}", True, mode_color)
        self.screen.blit(subtitle, subtitle.get_rect(center=(center_x, 148)))

        specs = [
            ("RESUME", "RESUME", (80, 225, 130)),
            ("CONTROLS", "CONTROLS", (120, 220, 255)),
            ("RESTART", "RESTART", (255, 225, 105)),
            ("MAIN_MENU", "MAIN MENU", (175, 195, 235)),
            ("QUIT", "QUIT", (255, 105, 105)),
        ]
        self._draw_buttons(
            specs,
            start_y=180,
            btn_width=246,
            btn_height=43,
            gap=52,
            center_x=center_x,
        )

        p_key = KeyBindings.format_key(self.keybindings.get_key("PAUSE"))
        hint = self.hint_font.render(
            f"Press {p_key} or ESC to resume", True, (130, 145, 175)
        )
        self.screen.blit(hint, hint.get_rect(center=(center_x, 498)))
        pygame.display.flip()

    def draw_game_over(self, score, best_score, lines_cleared):
        self._draw_overlay(board_alpha=205, sidebar_alpha=115)
        center_x = self._board_center_x()

        card = pygame.Rect(center_x - 172, 72, 344, 456)
        pygame.draw.rect(self.screen, (20, 25, 40), card, border_radius=12)
        pygame.draw.rect(self.screen, (220, 80, 80), card, 2, border_radius=12)

        title = self.header_font.render("GAME OVER", True, (255, 95, 95))
        self.screen.blit(title, title.get_rect(center=(center_x, 114)))

        is_new_best = score > 0 and score >= best_score
        banner_text = "* NEW HIGH SCORE! *" if is_new_best else "Board topped out"
        banner_color = (255, 225, 105) if is_new_best else (150, 165, 195)
        banner = self.body_font.render(banner_text, True, banner_color)
        self.screen.blit(banner, banner.get_rect(center=(center_x, 150)))

        stats_rect = pygame.Rect(center_x - 138, 174, 276, 104)
        pygame.draw.rect(self.screen, (13, 17, 28), stats_rect, border_radius=8)
        pygame.draw.rect(self.screen, (48, 60, 90), stats_rect, 1, border_radius=8)

        rows = [
            ("SCORE", str(score), (255, 225, 105)),
            ("BEST", str(max(score, best_score)), (120, 230, 255)),
            ("LINES", str(lines_cleared), (240, 242, 250)),
        ]
        for idx, (lbl, val, val_color) in enumerate(rows):
            ry = stats_rect.top + 14 + idx * 29
            lbl_surf = self.body_font.render(lbl, True, (155, 170, 197))
            val_surf = self.body_font.render(val, True, val_color)
            self.screen.blit(lbl_surf, (stats_rect.left + 20, ry))
            self.screen.blit(
                val_surf, (stats_rect.right - 20 - val_surf.get_width(), ry)
            )

        specs = [
            ("PLAY_AGAIN", "PLAY AGAIN", (80, 225, 130)),
            ("MAIN_MENU", "MAIN MENU", (120, 220, 255)),
            ("QUIT", "QUIT", (255, 105, 105)),
        ]
        self._draw_buttons(
            specs,
            start_y=300,
            btn_width=246,
            btn_height=46,
            gap=58,
            center_x=center_x,
        )

        hint = self.hint_font.render(
            "Enter/Click: Confirm | ESC: Menu", True, (130, 145, 175)
        )
        self.screen.blit(hint, hint.get_rect(center=(center_x, 498)))
        pygame.display.flip()

    def _activate_item(self, action, rect=None, click_pos=None):
        if action == "DIFFICULTY":
            if rect is not None and click_pos is not None:
                step = -1 if click_pos[0] < rect.left + rect.width // 3 else 1
            else:
                step = 1
            self.cycle_difficulty(step)
            return "DIFFICULTY"
        if action.startswith("REBIND:"):
            self.rebinding_action = action.split(":", 1)[1]
            self.rebind_status = ""
            return "START_REBIND"
        if action == "RESET_KEYS":
            self.keybindings.reset_defaults()
            self.rebinding_action = None
            self.rebind_status = "Restored default keybindings"
            return "RESET_KEYS"
        return action

    def handle_event(self, event, menu_type):
        items = self.MENU_ITEMS.get(menu_type, [])
        if not items:
            return None

        # Chế độ chờ người chơi nhấn phím mới khi đang đổi keybind
        if menu_type == "CONTROLS" and self.rebinding_action is not None:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.rebinding_action = None
                    self.rebind_status = "Canceled key change"
                elif event.key != pygame.K_UNKNOWN:
                    action = self.rebinding_action
                    action_label = self.keybindings.get_action_label(action)
                    key_label = KeyBindings.format_key(event.key)
                    swapped = self.keybindings.set_key(action, event.key)
                    if swapped:
                        swap_label = self.keybindings.get_action_label(swapped)
                        self.rebind_status = (
                            f"{action_label} -> {key_label} (swapped with {swap_label})"
                        )
                    else:
                        self.rebind_status = f"{action_label} bound to {key_label}"
                    self.rebinding_action = None
                return "KEYBIND_UPDATED"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for idx, (rect, action) in enumerate(self.button_rects):
                    if rect.collidepoint(event.pos):
                        self.selected_index = idx
                        self.rebinding_action = None
                        return self._activate_item(action, rect, event.pos)
                self.rebinding_action = None
                self.rebind_status = "Canceled key change"
            return None

        if event.type == pygame.MOUSEMOTION:
            for idx, (rect, _) in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_index = idx
                    break

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, (rect, action) in enumerate(self.button_rects):
                if rect.collidepoint(event.pos):
                    self.selected_index = idx
                    return self._activate_item(action, rect, event.pos)

        elif event.type == pygame.KEYDOWN:
            c = event.unicode.lower()
            nav_keys = {
                pygame.K_UP,
                pygame.K_DOWN,
                pygame.K_RETURN,
                pygame.K_KP_ENTER,
                pygame.K_SPACE,
            }
            if menu_type == "PAUSED":
                if event.key == pygame.K_ESCAPE:
                    return "RESUME"
                pause_key = self.keybindings.get_key("PAUSE")
                if pause_key not in nav_keys and self.keybindings.matches("PAUSE", event):
                    return "RESUME"
            if menu_type == "GAME_OVER" and event.key == pygame.K_ESCAPE:
                return "MAIN_MENU"
            if menu_type == "CONTROLS" and event.key in (
                pygame.K_ESCAPE,
                pygame.K_BACKSPACE,
            ):
                return "BACK"
            if menu_type == "MAIN" and (event.key == pygame.K_ESCAPE or c == 'q'):
                return "QUIT"

            if event.key == pygame.K_UP or (menu_type != "CONTROLS" and c == 'w'):
                self.selected_index = (self.selected_index - 1) % len(items)
            elif event.key == pygame.K_DOWN or (
                menu_type != "CONTROLS" and c in ('s', 'x')
            ):
                self.selected_index = (self.selected_index + 1) % len(items)
            elif menu_type == "CONTROLS" and self.selected_index >= len(
                KeyBindings.ACTIONS
            ) and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                reset_idx = len(KeyBindings.ACTIONS)
                self.selected_index = (
                    reset_idx + 1 if self.selected_index == reset_idx else reset_idx
                )
            elif items[self.selected_index] == "DIFFICULTY" and (
                event.key == pygame.K_LEFT or c == 'a'
            ):
                self.cycle_difficulty(-1)
                return "DIFFICULTY"
            elif items[self.selected_index] == "DIFFICULTY" and (
                event.key == pygame.K_RIGHT or c == 'd'
            ):
                self.cycle_difficulty(1)
                return "DIFFICULTY"
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self._activate_item(items[self.selected_index])

        return None


class Game:
    FPS = 60

    STATE_MENU = "MAIN"
    STATE_CONTROLS = "CONTROLS"
    STATE_PLAYING = "PLAYING"
    STATE_PAUSED = "PAUSED"
    STATE_GAME_OVER = "GAME_OVER"

    def __init__(self):
        pygame.init()
        self.clock = pygame.time.Clock()
        self.board = Board()                      # bàn chơi chính
        self.pieces = PieceManager()              # quản lý hàng đợi Next và ô Hold
        self.score = ScoreManager()               # quản lý điểm, độ khó và tốc độ rơi
        self.keybindings = KeyBindings()          # quản lý ánh xạ phím điều khiển tùy chỉnh
        self.renderer = Renderer(self.board)      # bộ vẽ giao diện bàn chơi
        self.menu = Menu(self.renderer.screen, self.keybindings)
        self.block = None                         # khối đang rơi hiện tại
        self.last_drop = pygame.time.get_ticks()  # thời điểm rơi gần nhất (ms)
        self.running = True                       # trạng thái vòng lặp ứng dụng
        self.state = self.STATE_MENU              # khởi đầu tại màn hình Main Menu
        self.controls_return_state = self.STATE_MENU
        self.menu.set_screen(self.STATE_MENU)

    @property
    def paused(self):
        return self.state == self.STATE_PAUSED

    def _new_block(self):
        # lấy khối tiếp theo từ hàng đợi 7-bag của PieceManager
        return self.pieces.pop_next()

    def _change_state(self, new_state):
        # chuyển trạng thái màn hình và làm mới bộ đếm thời gian khi quay lại chơi
        self.state = new_state
        if new_state in Menu.MENU_ITEMS:
            self.menu.set_screen(new_state)
        if new_state == self.STATE_PLAYING:
            self.last_drop = pygame.time.get_ticks()

    def start_new_game(self):
        # khởi tạo lại bàn chơi, hàng đợi khối, điểm số và bắt đầu ván mới
        self.board = Board()
        self.pieces.reset()
        self.score.reset(self.menu.selected_difficulty)
        self.block = self._new_block()
        self._change_state(self.STATE_PLAYING)

    def _try_move(self, dx, dy):
        # dịch khối theo (dx, dy) nếu không va chạm, trả về True nếu dịch được
        if self.block is not None and self.board.can_place(self.block, dx=dx, dy=dy):
            self.block.x += dx
            self.block.y += dy
            return True
        return False

    def _hold_current_block(self):
        # cất hoặc đổi khối đang rơi với ô Hold nếu lượt hiện tại chưa dùng Hold
        new_block, swapped = self.pieces.hold(self.block, self.board)
        if swapped:
            self.block = new_block
            self.last_drop = pygame.time.get_ticks()

    def _lock_block(self):
        # cố định khối chạm đáy vào bảng, mở khóa Hold, xóa dòng đầy và kiểm tra Game Over
        self.board.place(self.block)
        self.pieces.unlock_hold()
        removed = self.board.clear_lines()
        self.score.add_lines(removed)
        next_block = self._new_block()
        self.last_drop = pygame.time.get_ticks()
        if self.board.can_place(next_block):
            self.block = next_block
        else:
            self.block = None
            self._change_state(self.STATE_GAME_OVER)

    def _handle_playing_event(self, event):
        if event.type != pygame.KEYDOWN:
            return
        if self.keybindings.matches("PAUSE", event):
            self._change_state(self.STATE_PAUSED)
        elif self.block is not None:
            if self.keybindings.matches("MOVE_LEFT", event):
                self._try_move(-1, 0)
            elif self.keybindings.matches("MOVE_RIGHT", event):
                self._try_move(1, 0)
            elif self.keybindings.matches("SOFT_DROP", event):
                self._try_move(0, 1)
            elif self.keybindings.matches("ROTATE", event):
                self.block.rotate(self.board)
            elif self.keybindings.matches("HOLD", event):
                self._hold_current_block()
            elif self.keybindings.matches("HARD_DROP", event):
                while self._try_move(0, 1):
                    pass
                self._lock_block()

    def _handle_menu_action(self, action):
        if action in ("START", "RESTART", "PLAY_AGAIN"):
            self.start_new_game()
        elif action == "CONTROLS":
            self.controls_return_state = self.state
            self._change_state(self.STATE_CONTROLS)
        elif action == "BACK":
            self._change_state(self.controls_return_state)
        elif action == "MAIN_MENU":
            self._change_state(self.STATE_MENU)
        elif action == "RESUME":
            self._change_state(self.STATE_PLAYING)
        elif action == "QUIT":
            self.running = False

    def handle_input(self):
        # điều phối sự kiện bàn phím, chuột và đóng cửa sổ theo trạng thái hiện tại
        state_at_frame_start = self.state
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue
            # tránh sự kiện thừa trong cùng 1 frame kích hoạt nhầm nút ở màn hình mới
            if self.state != state_at_frame_start:
                continue

            if self.state == self.STATE_PLAYING:
                self._handle_playing_event(event)
            else:
                action = self.menu.handle_event(event, self.state)
                self._handle_menu_action(action)

    def update(self):
        # cập nhật hiệu ứng nền menu hoặc cho khối rơi tự động khi đang chơi
        if self.state in (self.STATE_MENU, self.STATE_CONTROLS):
            self.menu.update_background()
            return
        if self.state != self.STATE_PLAYING:
            return
        now = pygame.time.get_ticks()
        if now - self.last_drop >= self.score.drop_interval:
            self.last_drop = now
            if not self._try_move(0, 1):
                self._lock_block()

    def _draw_board_frame(self, flip=True):
        self.renderer.draw(
            self.board,
            self.block,
            self.score.score,
            self.score.best_score,
            self.score.lines_cleared,
            self.score.difficulty,
            keybindings=self.keybindings,
            held_kind=self.pieces.held_kind,
            can_hold=self.pieces.can_hold,
            next_kinds=self.pieces.peek_next(),
            flip=flip,
        )

    def render(self):
        if self.state == self.STATE_MENU:
            self.menu.draw_main_menu(self.score.best_score)
        elif self.state == self.STATE_CONTROLS:
            self.menu.draw_controls()
        elif self.state == self.STATE_PLAYING:
            self._draw_board_frame(flip=True)
        elif self.state == self.STATE_PAUSED:
            self._draw_board_frame(flip=False)
            self.menu.draw_pause_menu(self.score.difficulty)
        elif self.state == self.STATE_GAME_OVER:
            self._draw_board_frame(flip=False)
            self.menu.draw_game_over(
                self.score.score, self.score.best_score, self.score.lines_cleared
            )

    def run(self):
        # vòng lặp chính của trò chơi, đảm bảo đóng cửa sổ pygame an toàn khi kết thúc
        try:
            while self.running:
                self.handle_input()
                self.update()
                self.render()
                self.clock.tick(self.FPS)
        finally:
            pygame.quit()
H = 20
W = 15
CELL = 30  # kích thước 1 ô (pixel)
DROP_INTERVAL = 500       # Thời gian giữa mỗi lần rơi (ms)
MIN_DROP_INTERVAL = 80    # Tốc độ rơi tối đa
SPEEDUP_PER_LINE = 35     # Giảm 35 ms mỗi dòng được xóa

board = [[' '] * W for _ in range(H)]

x = y = b = 0
blocks = [
    [" I  ",
     " I  ",
     " I  ",
     " I  "],
    [" I  ",
     " I  ",
     " I  ",
     " I  "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     "IIII",
     "    ",
     "    "],
    ["    ",
     " OO ",
     " OO ",
     "    "],
    ["    ",
     " T  ",
     "TTT ",
     "    "],
    ["    ",
     " SS ",
     "SS  ",
     "    "],
    ["    ",
     "ZZ  ",
     " ZZ ",
     "    "],
    ["    ",
     "J   ",
     "JJJ ",
     "    "],
    ["    ",
     "  L ",
     "LLL ",
     "    "],
]

currentBlock = []

# Màu cho từng ký tự (thay cho việc in ký tự ra console)
COLORS = {
    '#': (110, 110, 110),
    'I': (0, 240, 240),
    'O': (240, 240, 0),
    'T': (160, 0, 240),
    'S': (0, 240, 0),
    'Z': (240, 0, 0),
    'J': (0, 0, 240),
    'L': (240, 160, 0),
}
# ===================== TÍNH ĐIỂM =====================
score = 0
# Số điểm theo số dòng xóa cùng lúc (kiểu Tetris cổ điển)
LINE_SCORES = {0: 0, 1: 100, 2: 300, 3: 500, 4: 800}


def countFullLines():
    #Đếm số dòng đã đầy trên board (gọi TRƯỚC removeLine).
    count = 0
    for i in range(1, H - 1):
        if all(board[i][j] != ' ' for j in range(W)):
            count += 1
    return count

def addScore(lines):
    #Cộng điểm theo số dòng vừa xóa và cập nhật tiêu đề cửa sổ.
    global score
    score += LINE_SCORES.get(lines, 0)
    pygame.display.set_caption(f"Tetris - Score: {score}")


screen = None
font = None


def canMove(dx, dy):
    for i in range(4):
        for j in range(4):
            if currentBlock[i][j] != ' ':
                xt = x + j + dx
                yt = y + i + dy
                if xt < 1 or xt >= W - 1 or yt >= H - 1:
                    return False
                if board[yt][xt] != ' ':
                    return False
    return True


def block2Board():
    for i in range(4):
        for j in range(4):
            if currentBlock[i][j] != ' ':
                board[y + i][x + j] = currentBlock[i][j]


def boardDelBlock():
    for i in range(4):
        for j in range(4):
            if currentBlock[i][j] != ' ':
                board[y + i][x + j] = ' '


def initBoard():
    for i in range(H):
        for j in range(W):
            if i == 0 or i == H - 1 or j == 0 or j == W - 1:
                board[i][j] = '#'
            else:
                board[i][j] = ' '


def draw():
    # tương đương system("cls") + in board
    screen.fill((0, 0, 0))
    for i in range(H):
        for j in range(W):
            c = board[i][j]
            if c != ' ':
                rect = pygame.Rect(j * CELL, i * CELL, CELL, CELL)
                pygame.draw.rect(screen, COLORS[c], rect)
                pygame.draw.rect(screen, (0, 0, 0), rect, 1)
                text = font.render(c, True, (0, 0, 0))
                screen.blit(text, text.get_rect(center=rect.center))
    pygame.display.flip()
# ===================== GIAO DIỆN Ô VUÔNG =====================
def draw():
    screen.fill((0, 0, 0))
    for i in range(H):
        for j in range(W):
            c = board[i][j]
            if c == ' ':
                continue
            px, py = j * CELL, i * CELL
            color = COLORS[c]

            # nền ô (chừa 1 pixel mỗi cạnh để các ô tách nhau rõ)
            pygame.draw.rect(screen, color, (px + 1, py + 1, CELL - 2, CELL - 2))

            # viền sáng bên trong cho ra dạng khối nổi (bỏ qua tường '#')
            if c != '#':
                light = tuple(min(255, v + 70) for v in color)
                pygame.draw.rect(screen, light,
                                 (px + 3, py + 3, CELL - 6, CELL - 6), 2)
    pygame.display.flip()
# =============================================================

def removeLine():
    global DROP_INTERVAL

    removed_lines = 0
    i = H - 2

    while i > 0:
        if all(board[i][j] != ' ' for j in range(1, W - 1)):
            removed_lines += 1

            for ii in range(i, 1, -1):
                for jj in range(1, W - 1):
                    board[ii][jj] = board[ii - 1][jj]

            for jj in range(1, W - 1):
                board[1][jj] = ' '

            draw()
            pygame.event.pump()
            pygame.time.delay(200)

            i += 1

        i -= 1

    # Tăng tốc độ rơi dựa trên số dòng vừa xóa
    if removed_lines > 0:
        DROP_INTERVAL = max(
            MIN_DROP_INTERVAL,
            DROP_INTERVAL - SPEEDUP_PER_LINE * removed_lines
        )

    return removed_lines

def main():
    global x, y, b, screen, font, currentBlock
    pygame.init()
    screen = pygame.display.set_mode((W * CELL, H * CELL))
    pygame.display.set_caption("Tetris")
    font = pygame.font.SysFont("consolas", 20, bold=True)
    clock = pygame.time.Clock()

    x = 5
    y = 0
    b = random.randrange(9, 16)  # I, O, T, S, Z, J, L
    currentBlock = blocks[b].copy()
    initBoard()

    last_drop = pygame.time.get_ticks()
    running = True
    while running:
        boardDelBlock()

        # tương đương kbhit() / getch()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                c = event.unicode
                if c == 'a' and canMove(-1, 0):
                    x -= 1
                if c == 'd' and canMove(1, 0):
                    x += 1
                if c == 'x' and canMove(0, 1):
                    y += 1
                if c == 'w':
                    rotateBlock(currentBlock, board, x, y)
                if c == 'q':
                    running = False

        # tương đương _sleep(500): cứ 500ms thì khối rơi 1 ô
        now = pygame.time.get_ticks()
        if now - last_drop >= DROP_INTERVAL:
            last_drop = now
            if canMove(0, 1):
                y += 1
            else:
                block2Board()

                lines_removed = removeLine()
                addScore(lines_removed)

                x = 5
                y = 0
                b = random.randrange(9, 16)
                currentBlock = blocks[b].copy()

        block2Board()
        draw()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    Game().run()
