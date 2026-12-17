"""Edit these defaults to tune the game or its networking."""
from dataclasses import dataclass

TITLE = "LAST ZONE"
HOST = "0.0.0.0"
LOCAL_HOST = "127.0.0.1"
PORT = 5000
MIN_PLAYERS, MAX_PLAYERS = 2, 8
MAP_WIDTH, MAP_HEIGHT = 1000, 700
PLAYER_RADIUS = 13
MAX_HP = 100
MOVE_SPEED = 200.0
MATCH_DURATION = 150
ZONE_STAGES = ((0, 20, 300), (20, 50, 230), (50, 80, 170),
               (80, 110, 110), (110, 140, 40), (140, 150, 0))  # the last zone closes
ZONE_DAMAGE = 10.0
COUNTDOWN = 3.0
RESULT_MIN_DISPLAY = 1.0
MAX_STAMINA = 100
DASH_MULTIPLIER, DASH_DURATION, DASH_COST, DASH_REGEN = 2.05, 0.24, 30, 19
BOOST_MULTIPLIER, BOOST_DURATION = 1.35, 5.0
REFLECT_DURATION = 6.0
LAG_DURATION, LAG_DROP_CHANCE = 4.0, 0.45
# (heal, boost, reflect, lag) spawn weights
ITEM_WEIGHTS = (35, 30, 25, 10)
# A dash that reaches another player knocks them back KNOCK_SPEED * KNOCK_DURATION px.
KNOCK_SPEED, KNOCK_DURATION, KNOCK_REACH = 550, 0.2, 4
HEAL_AMOUNT, ITEM_RADIUS, ITEM_LIMIT, ITEM_INTERVAL = 25, 11, 6, 5.0
OBSTACLES = ((150, 150, 125, 56), (725, 127, 101, 90), (381, 235, 71, 106),
             (566, 354, 101, 46), (178, 478, 127, 59), (718, 494, 105, 69),
             (448, 520, 110, 44), (475, 100, 85, 35))
COLORS = ((98, 228, 183), (252, 189, 103), (117, 184, 255), (243, 143, 170),
          (190, 167, 255), (235, 226, 126), (106, 216, 236), (221, 231, 237))

# The client sends one INPUT per server tick so its prediction can replay inputs 1:1.
# Snapshots every tick: other players are drawn closer to real time (see docs/VERIFICATION.md).
TICK_RATE, SNAPSHOT_RATE, FPS = 20, 20, 60
MAX_DATAGRAM = 1200
MAX_NAME = 16
HEARTBEAT_INTERVAL, PING_INTERVAL, LOBBY_INTERVAL = 0.75, 0.85, 0.35
CONNECTION_TIMEOUT, RECONNECT_WINDOW, CONNECT_TIMEOUT = 4.0, 20.0, 6.0
SESSION_SAVE_INTERVAL = 2.0
# Each INPUT is one movement tick. Late inputs wait in a short queue instead of being skipped.
INPUT_BURST = 4  # most queued inputs one server tick may catch up on
INPUT_QUEUE = 8  # older queued inputs beyond this are dropped
INPUT_GAP_FILL = 2  # missing seqs repeated with the newest keys after a lost INPUT
INPUT_REDUNDANCY = 3  # earlier inputs repeated in each INPUT, so a lost one is recovered exactly
INPUT_RESERVE_MAX = 1  # spare steps held for a player whose inputs miss ticks (+50 ms each)
INPUT_RESERVE_DECAY = 200  # ticks (10 s) of the spare going unused before it is dropped
RETRY_INTERVAL, RELIABLE_TIMEOUT = 0.25, 6.5
CHAT_MAX = 80  # characters per chat message
CHAT_BURST, CHAT_INTERVAL = 3, 1.5  # per player: up to 3 at once, then one per 1.5 s
CHAT_GAP_WAIT = RELIABLE_TIMEOUT  # a missing message older than this is skipped
CHAT_HISTORY = 50
CHAT_SHOW = 10  # seconds a chat line stays over the arena
RATE_PER_PEER, RATE_BURST, RECEIVE_BUDGET = 75, 100, 128
INTERPOLATION_DELAY = 0.10  # starting / fixed delay: two snapshot intervals survive one loss
INTERP_ADAPTIVE = True  # follow measured jitter and loss instead of the fixed delay
INTERP_MIN, INTERP_MAX = 0.05, 0.30  # adaptive delay bounds in seconds
INTERP_WINDOW = 60  # snapshots (3 s) of delivery history the adaptive delay looks at
INTERP_PERCENTILE = 0.9  # cover this share of recent deliveries; the rest may briefly hold
INTERP_MARGIN = 0.005  # seconds added on top of the measured need
INTERP_RAISE, INTERP_LOWER = 0.25, 0.03  # seconds of delay change per second: up fast, down gently
PREDICTION_SMOOTHING = 0.1  # seconds for a correction to fade by 63%
PREDICTION_SNAP = 80  # px; larger corrections jump instead of sliding
SIM_DELAYS = (0, 50, 100, 200)
SIM_LOSSES = (0, 5, 10, 20)
SIM_REORDER_EXTRA = 0.17
SIM_REORDER_CHANCE = 0.30
VIEW_WIDTH, VIEW_HEIGHT = 1320, 820
MIN_WINDOW = (790, 500)


@dataclass(frozen=True)
class Rules:
    duration: int = MATCH_DURATION
    speed: float = MOVE_SPEED
    damage: float = ZONE_DAMAGE
    max_players: int = MAX_PLAYERS
