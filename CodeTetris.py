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


class Renderer:

    CELL_SIZE = 30
    SIDEBAR_WIDTH = 180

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
        self.board_width = board.w * self.CELL_SIZE
        self.board_height = board.h * self.CELL_SIZE
        self.screen = pygame.display.set_mode(
            (self.board_width + self.SIDEBAR_WIDTH, self.board_height)
        )
        pygame.display.set_caption('Tetris OOP')
        self.title_font = pygame.font.SysFont('consolas', 26, bold=True)
        self.text_font = pygame.font.SysFont('consolas', 16, bold=True)
        self.value_font = pygame.font.SysFont('consolas', 22, bold=True)
        self.hint_font = pygame.font.SysFont('consolas', 13)

    def _draw_cell(self, row, col, kind):
        if kind == ' ':
            return
        color = self.COLORS[kind]
        rect = pygame.Rect(
            col * self.CELL_SIZE + 1,
            row * self.CELL_SIZE + 1,
            self.CELL_SIZE - 2,
            self.CELL_SIZE - 2,
        )
        pygame.draw.rect(self.screen, color, rect, border_radius=2)
        if kind != '#':
            light = tuple(min(255, value + 70) for value in color)
            pygame.draw.rect(self.screen, light, rect.inflate(-6, -6), 2, border_radius=2)

    def draw(
        self,
        board,
        block,
        score,
        best_score=0,
        lines_cleared=0,
        difficulty="NORMAL",
        flip=True,
    ):
        self.screen.fill((10, 12, 20))

        # Ve cac o da co dinh va tuong.
        for row, cells in enumerate(board.grid):
            for col, kind in enumerate(cells):
                self._draw_cell(row, col, kind)

        # Ve block dang roi rieng, khong ghi vao Board.grid.
        if block is not None:
            for row, col, kind in block.cells():
                if 0 <= row < board.h and 0 <= col < board.w:
                    self._draw_cell(row, col, kind)

        # Khu vuc thong tin nam ben phai ban choi.
        sidebar = pygame.Rect(
            self.board_width, 0, self.SIDEBAR_WIDTH, self.board_height
        )
        pygame.draw.rect(self.screen, (24, 29, 43), sidebar)
        x = self.board_width + 18

        self.screen.blit(
            self.title_font.render('TETRIS', True, (240, 242, 250)), (x, 28)
        )
        pygame.draw.line(
            self.screen,
            (48, 58, 84),
            (x, 68),
            (self.board_width + self.SIDEBAR_WIDTH - 18, 68),
            2,
        )

        self.screen.blit(
            self.text_font.render('SCORE', True, (155, 170, 197)), (x, 86)
        )
        self.screen.blit(
            self.title_font.render(str(score), True, (255, 225, 105)), (x, 110)
        )

        self.screen.blit(
            self.text_font.render('BEST', True, (155, 170, 197)), (x, 162)
        )
        self.screen.blit(
            self.value_font.render(str(max(score, best_score)), True, (120, 230, 255)),
            (x, 184),
        )

        self.screen.blit(
            self.text_font.render('LINES', True, (155, 170, 197)), (x, 234)
        )
        self.screen.blit(
            self.value_font.render(str(lines_cleared), True, (240, 242, 250)),
            (x, 256),
        )

        self.screen.blit(
            self.text_font.render('MODE', True, (155, 170, 197)), (x, 308)
        )
        mode_color = self.DIFFICULTY_COLORS.get(difficulty, (240, 242, 250))
        badge_rect = pygame.Rect(x, 332, self.SIDEBAR_WIDTH - 36, 30)
        pygame.draw.rect(self.screen, (15, 19, 30), badge_rect, border_radius=6)
        pygame.draw.rect(self.screen, mode_color, badge_rect, 1, border_radius=6)
        mode_surf = self.text_font.render(difficulty, True, mode_color)
        self.screen.blit(mode_surf, mode_surf.get_rect(center=badge_rect.center))

        # Goi y phim tat nhanh o cuoi sidebar.
        self.screen.blit(
            self.hint_font.render('P / ESC : Pause', True, (130, 145, 175)),
            (x, self.board_height - 58),
        )
        self.screen.blit(
            self.hint_font.render('SPACE   : Drop', True, (130, 145, 175)),
            (x, self.board_height - 36),
        )

        if flip:
            pygame.display.flip()


class Game:
    FPS = 60

    def __init__(self):
        pygame.init()
        self.clock = pygame.time.Clock()
        self.board = Board()                      # bàn chơi chính
        self.score = ScoreManager()               # quản lý điểm và tốc độ rơi
        self.renderer = Renderer(self.board)      # bộ vẽ giao diện
        self.block = self._new_block()            # khối đang rơi hiện tại
        self.last_drop = pygame.time.get_ticks()  # thời điểm rơi gần nhất (ms)
        self.running = True                       # trạng thái vòng lặp game
        self.paused = False                       # trạng thái tạm dừng game

    def _new_block(self):
        # tạo ngẫu nhiên 1 trong 7 loại khối Tetris từ SHAPES
        return Block(random.choice(list(SHAPES.keys())))

    def _try_move(self, dx, dy):
        # dịch khối theo (dx, dy) nếu không va chạm, trả về True nếu dịch được
        if self.board.can_place(self.block, dx=dx, dy=dy):
            self.block.x += dx
            self.block.y += dy
            return True
        return False

    def _lock_block(self):
        # cố định khối chạm đáy vào bảng, xóa dòng đầy và sinh khối mới
        self.board.place(self.block)
        removed = self.board.clear_lines()
        self.score.add_lines(removed)
        self.block = self._new_block()
        self.last_drop = pygame.time.get_ticks()
        if not self.board.can_place(self.block):
            self.running = False

    def handle_input(self):
        # lắng nghe sự kiện bàn phím (A/D/X/W, phím mũi tên, Space, P) và đóng cửa sổ
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                c = event.unicode.lower()
                if c == 'q' or event.key == pygame.K_ESCAPE:
                    self.running = False
                elif c == 'p':
                    self.paused = not self.paused
                    self.last_drop = pygame.time.get_ticks()
                elif not self.paused:
                    if c == 'a' or event.key == pygame.K_LEFT:
                        self._try_move(-1, 0)
                    elif c == 'd' or event.key == pygame.K_RIGHT:
                        self._try_move(1, 0)
                    elif c == 'x' or event.key == pygame.K_DOWN:
                        self._try_move(0, 1)
                    elif c == 'w' or event.key == pygame.K_UP:
                        self.block.rotate(self.board)
                    elif event.key == pygame.K_SPACE:
                        while self._try_move(0, 1):
                            pass
                        self._lock_block()

    def update(self):
        # tự động cho khối rơi theo chu kỳ drop_interval khi không tạm dừng
        if self.paused:
            return
        now = pygame.time.get_ticks()
        if now - self.last_drop >= self.score.drop_interval:
            self.last_drop = now
            if not self._try_move(0, 1):
                self._lock_block()

    def run(self):
        # vòng lặp chính của trò chơi, đảm bảo đóng cửa sổ pygame an toàn khi kết thúc
        try:
            while self.running:
                self.handle_input()
                self.update()
                self.renderer.draw(self.board, self.block, self.score.score)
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
