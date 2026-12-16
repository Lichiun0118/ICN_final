from pathlib import Path
import time

import pygame as pg

from client import i18n, settings as prefs
from client.game_client import GameClient
from client.host import HostedServer
from client.i18n import tr
from client.input_handler import movement
from client.reconnect import ResumeStore, session_path
from client.renderer import Renderer
from network.simulator import Simulator
from network.statistics import csv_writer
from shared import config as C
from shared.protocol import LOBBY, COUNTDOWN, PLAYING, RESULTS, RECONNECT_EXPIRED, name as valid_name


def _setting(key):
    return property(lambda self: self.settings[key],
                    lambda self, value: self.settings.__setitem__(key, value))


class Game:
    overlay, test_mode, delay, loss, reorder = map(
        _setting, ("overlay", "test_mode", "delay", "loss", "reorder"))

    def __init__(self, args):
        # Saved settings first; options given on the command line win over them.
        self.settings = prefs.load()
        if getattr(args, "name", None):
            self.settings["name"] = args.name
        if getattr(args, "host", None):
            self.settings["host"] = args.host
        if getattr(args, "port", None):
            self.settings["port"] = args.port
        if getattr(args, "test_mode", False):
            self.settings.update(test_mode=True, overlay=True, delay=args.delay, loss=args.loss,
                                 reorder=args.reorder)
        i18n.language = self.settings["language"]
        pg.display.init()
        pg.font.init()
        pg.display.set_caption(C.TITLE)
        desktop_width, desktop_height = pg.display.get_desktop_sizes()[0]
        self.windowed_size = (max(C.MIN_WINDOW[0], min(C.VIEW_WIDTH, desktop_width - 80)),
                              max(C.MIN_WINDOW[1], min(C.VIEW_HEIGHT, desktop_height - 110)))
        self.window = None
        self.apply_display()
        self.renderer = Renderer()
        self.next_frame = 0.0
        self.fields = {"name": self.settings["name"], "host": self.settings["host"],
                       "port": str(self.settings["port"])}
        self.page = "menu"
        self.focus = None
        self.chat_text = ""
        self.message = ""
        self.client = None
        self.hosted = None
        self.resume_store = None
        self.next_save = 0.0
        self.running = True
        self.quitting = False
        self.requested_ready = None
        self.requested_eid = None
        self.spectating = None
        self.csv_file = self.writer = None
        self.csv_path = args.csv
        self.csv_start = self.csv_next = 0.0

    def apply_display(self):
        if self.settings["fullscreen"]:
            self.window = pg.display.set_mode((0, 0), pg.FULLSCREEN)
        else:
            self.window = pg.display.set_mode(self.windowed_size, pg.RESIZABLE)

    def save_settings(self):
        self.settings["name"] = self.fields["name"].strip()[:C.MAX_NAME]
        self.settings["host"] = self.fields["host"].strip()[:253] or C.LOCAL_HOST
        if self.fields["port"].isdigit() and 1 <= int(self.fields["port"]) <= 65535:
            self.settings["port"] = int(self.fields["port"])
        prefs.save(self.settings)

    def change_setting(self, key):
        value = self.settings[key]
        self.settings[key] = prefs.cycle(key, value) if key in prefs.CHOICES else not value
        if key == "language":
            i18n.language = self.settings[key]
        elif key == "fullscreen":
            self.apply_display()
        self.save_settings()

    def room_rules(self):
        s = self.settings
        return C.Rules(s["duration"], float(s["speed"]), float(s["damage"]), s["max_players"])

    def open_csv(self):
        if self.csv_path:
            path = Path(self.csv_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            self.csv_file = path.open("w", newline="", encoding="utf-8")

    def log_stats(self, now):
        c = self.client
        if not self.csv_file or not c or c.status != "connected" or now < self.csv_next:
            return
        self.csv_next = now + 1
        if self.csv_start == 0:
            self.csv_start = now
        row = {
            "seconds": round(now - self.csv_start, 3), "player": c.name, "phase": c.phase,
            "delay_ms_each_way": self.delay if self.test_mode else 0,
            "configured_loss_pct_each_way": self.loss if self.test_mode else 0,
            "reorder": self.test_mode and self.reorder, **c.stats.row(c.latency, c.rates),
            "prediction_error_px": c.prediction_error,
            "starved_pct": round(c.interpolation.starved_pct, 2),
        }
        if not self.writer:
            self.writer = csv_writer(self.csv_file, list(row))
        self.writer.writerow(row)
        self.csv_file.flush()

    def change_focus(self, field=None):
        self.focus = field
        if field:
            pg.key.start_text_input()
        else:
            pg.key.stop_text_input()

    def edit(self, text):
        active = self.focus
        if active == "name":
            self.fields[active] += "".join(ch for ch in text if ch.isprintable())
            self.fields[active] = self.fields[active][:C.MAX_NAME]
        elif active == "port":
            self.fields[active] = (self.fields[active] + "".join(ch for ch in text if ch in "0123456789"))[:5]
        elif active == "chat":
            typed = self.chat_text + "".join(ch for ch in text if ch.isprintable())
            self.chat_text = typed[:C.CHAT_MAX]
        elif active == "host":
            self.fields[active] = (self.fields[active] + "".join(
                ch for ch in text if ch.isascii() and (ch.isalnum() or ch in ".-")))[:253]

    def drop_client(self):
        if self.client:
            self.client.close()
            self.client = None
        self.resume_store = None
        self.next_save = 0.0
        self.requested_ready = self.requested_eid = self.spectating = None

    def stop_hosting(self):
        if self.hosted:
            self.hosted.stop()
            self.hosted = None

    def begin_hosting(self, now):
        port = self.fields["port"]
        if not valid_name(self.fields["name"].strip()):
            self.message = tr("Enter a printable player name up to {max} characters.", max=C.MAX_NAME)
            return
        if not port.isdigit() or not 1 <= int(port) <= 65535:
            self.message = "Enter a valid UDP port between 1 and 65535."
            return
        self.drop_client()
        self.stop_hosting()
        try:
            self.hosted = HostedServer(int(port), self.room_rules())
        except OSError:
            self.message = tr("UDP port {port} is already in use. Try another port.", port=port)
            return
        self.begin_connection(now, C.LOCAL_HOST)
        if not self.client:
            self.stop_hosting()

    def begin_connection(self, now, host=None):
        pname = self.fields["name"].strip()
        host = host or self.fields["host"].strip()
        if not valid_name(pname):
            self.message = tr("Enter a printable player name up to {max} characters.", max=C.MAX_NAME)
            return
        if not host or not self.fields["port"].isdigit() or not 1 <= int(self.fields["port"]) <= 65535:
            self.message = "Enter a server IPv4 address or hostname and a valid UDP port."
            return
        self.drop_client()
        sim = Simulator(self.test_mode, self.delay, self.loss, self.reorder)
        try:
            self.client = GameClient(host, int(self.fields["port"]), pname, sim,
                                     predict=self.settings["prediction"],
                                     interp=self.settings["interp"])
        except OSError:
            self.message = "Could not open a UDP connection. Check the server address."
            return
        self.message = ""
        self.save_settings()
        self.resume_store = ResumeStore(session_path(host, int(self.fields["port"]), pname))
        self.client.token = self.resume_store.load()
        if self.hosted and self.client.token:
            # A room we just opened cannot know a session from an earlier room.
            self.resume_store.remove(self.client.token)
            self.client.token = None
        self.client.connect(now, resume=self.client.token is not None)
        self.change_focus()

    def leave(self, now):
        if self.resume_store:
            self.resume_store.remove(self.client.token)
        self.client.leave(now)

    def request_quit(self, now):
        self.quitting = True
        if self.client and self.client.status == "connected":
            self.leave(now)
        else:
            self.running = False

    def action(self, action, now):
        if action is None:
            self.change_focus()
            return
        if action in self.fields:
            self.change_focus(action)
            return
        self.change_focus()
        if action in ("join", "hostgame", "settings", "menu"):
            if self.page == "lost" or action == "menu":
                self.drop_client()
                self.stop_hosting()
            self.page, self.message = action, ""
            if action in ("join", "hostgame"):
                self.change_focus("name")
        elif action == "quit":
            self.request_quit(now)
        elif action == "connect":
            self.begin_connection(now)
        elif action == "create":
            self.begin_hosting(now)
        elif action == "resume":
            self.client.connect(now, resume=True)
            self.message = "Reconnecting…"
        elif action.startswith("set:"):
            self.change_setting(action[4:])
        elif self.client:
            c = self.client
            if action == "disconnect":
                self.leave(now)
            elif action == "ready":
                mine = next((p[3] for p in c.lobby if p[0] == c.id), False)
                target = not (mine if self.requested_ready is None else self.requested_ready)
                self.requested_eid = c.ready(target, now)
                self.requested_ready = target
            elif action == "start":
                c.control("START_REQUEST", now, epoch=c.epoch)
            elif action == "return":
                c.control("RETURN_LOBBY", now, epoch=c.epoch)

    def spectate(self, step=0):
        c = self.client
        if not c or not c.state:
            return
        survivors = [p[0] for p in c.state["p"] if p[5] & 1]
        if c.id in survivors or not survivors:
            self.spectating = None
        elif self.spectating not in survivors:
            self.spectating = survivors[0]
        elif step:
            self.spectating = survivors[(survivors.index(self.spectating) + step) % len(survivors)]

    def event(self, event, now):
        if event.type == pg.QUIT:
            self.request_quit(now)
        elif event.type == pg.VIDEORESIZE and not self.settings["fullscreen"]:
            width = max(C.MIN_WINDOW[0], event.w)
            height = max(C.MIN_WINDOW[1], event.h)
            self.windowed_size = width, height
            if (width, height) != (event.w, event.h):
                self.window = pg.display.set_mode((width, height), pg.RESIZABLE)
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.action(self.renderer.view.action_at(event.pos, self.window), now)
        elif event.type == pg.TEXTINPUT and self.focus:
            self.edit(event.text)
        elif event.type == pg.KEYDOWN:
            self.keydown(event.key, now)

    def keydown(self, key, now):
        if self.focus == "chat":
            self.chat_key(key, now)
        elif key == pg.K_RETURN and self.chat_ready:
            self.chat_text = ""
            self.change_focus("chat")
        elif key == pg.K_F3:
            self.overlay = not self.overlay
        elif key == pg.K_F11:
            self.change_setting("fullscreen")
        elif self.page in ("join", "hostgame"):
            if key == pg.K_BACKSPACE and self.focus:
                self.fields[self.focus] = self.fields[self.focus][:-1]
            elif key == pg.K_TAB:
                order = ["name", "port"] if self.page == "hostgame" else list(self.fields)
                self.change_focus(order[(order.index(self.focus) + 1) % len(order)]
                                  if self.focus in order else "name")
            elif key == pg.K_RETURN and not self.client:
                if self.page == "hostgame":
                    self.begin_hosting(now)
                else:
                    self.begin_connection(now)
            elif key == pg.K_ESCAPE:
                self.action("menu", now)
        elif self.page in ("settings", "lost") and key == pg.K_ESCAPE:
            self.action("menu", now)
        elif self.page == "match" and self.client and not self.client.leaving:
            if key in (pg.K_LSHIFT, pg.K_RSHIFT):
                self.client.keys_changed(movement(), dash=True)
            elif key in (pg.K_q, pg.K_e):
                self.spectate(-1 if key == pg.K_q else 1)

    @property
    def chat_ready(self):
        c = self.client
        return (c is not None and c.status == "connected" and not c.leaving
                and self.page in ("lobby", "match", "results"))

    def chat_key(self, key, now):
        if key == pg.K_RETURN:
            if self.chat_text.strip() and self.chat_ready:
                self.client.say(self.chat_text, now)
            self.chat_text = ""
            self.change_focus()
        elif key == pg.K_ESCAPE:
            self.chat_text = ""
            self.change_focus()
        elif key == pg.K_BACKSPACE:
            self.chat_text = self.chat_text[:-1]

    def update(self, now):
        c = self.client
        if c is None:
            return
        if self.focus == "chat" and not self.chat_ready:
            self.change_focus()
        typing = self.focus == "chat"
        c.keys_changed(movement() if self.page == "match" and not typing else 0)
        c.update(now)
        if c.status == "connected":
            if self.resume_store and not c.leaving and now >= self.next_save:
                self.resume_store.save(c.token)
                self.next_save = now + C.SESSION_SAVE_INTERVAL
            page = {LOBBY: "lobby", COUNTDOWN: "lobby", PLAYING: "match", RESULTS: "results"}[c.phase]
            if self.page != page or self.requested_eid not in c.reliable.pending:
                confirmed = next((p[3] for p in c.lobby if p[0] == c.id), None)
                if confirmed == self.requested_ready or self.page != page:
                    self.requested_ready = self.requested_eid = None
            self.page = page
            if page == "match":
                self.spectate()
            self.log_stats(now)
        elif c.status == "left":
            self.drop_client()
            self.page, self.message = "hostgame" if self.hosted else "join", ""
            self.stop_hosting()
            if self.quitting:
                self.running = False
        elif c.status in ("lost", "shutdown"):
            self.page, self.message = "lost", c.error
            if c.status == "shutdown" and self.resume_store:
                self.resume_store.remove(c.token)
            if self.quitting:
                self.running = False
        elif c.status == "failed":
            self.message = c.error
            if c.error == RECONNECT_EXPIRED and c.token and self.page in ("join", "hostgame"):
                self.resume_store.remove(c.token)
                c.token = None
                c.connect(now)
            elif self.page != "lost":
                self.drop_client()
                self.stop_hosting()
        elif c.status == "connecting" and c.error:
            self.message = c.error

    def pace(self):
        """Wait for the next frame on a steady 1/FPS grid.

        pygame's Clock.tick sleeps through SDL_Delay, which on Windows wakes on the
        15.6 ms system timer: about three in four frames took 31 ms, so other players
        moved 3 px one frame and 6 px the next. time.sleep is high resolution on Windows
        since Python 3.11.
        """
        now = time.perf_counter()
        frame = 1 / self.settings["fps"]
        self.next_frame = max(self.next_frame + frame, now - frame)
        if self.next_frame > now:
            time.sleep(self.next_frame - now)

    def run(self):
        try:
            self.open_csv()
            while self.running:
                now = time.perf_counter()  # smooth frames; monotonic() is coarse on Windows
                for event in pg.event.get():
                    self.event(event, now)
                self.update(now)
                if self.running:
                    self.renderer.draw(self, now)
                self.pace()
        finally:
            self.save_settings()
            self.drop_client()
            self.stop_hosting()
            if self.csv_file:
                self.csv_file.close()
            pg.quit()
