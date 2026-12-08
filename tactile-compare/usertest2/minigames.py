"""Playable minigames for user test 2: one game engine run by the test server (tactile-compare/server.py).

The test page sends pointer input here and gets back what the game drew, so the minigames behave exactly
as in the game (pins that disappear when swept, fading, target sounds, completion). Each start makes a
fresh engine in a temporary save folder and sets it up the way engine/tools/tactile_audit.py reaches
that minigame; the participant's own saves are never touched.

A run counts as finished ("done") when the game leaves the minigame's page (watering, fertilizer,
harvest, cooking, egg collecting, shearing) or a resource goes up (a mineral at the mine, a fish at the
lake). A missed cast or a broken-off attempt is recorded by the experimenter (실패·포기).
"""
import copy
import random
import shutil
import sys
import tempfile
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

# Minigame key (as in tools/build_test2.py MINIGAMES) -> tactile_audit scenario name.
SCENARIOS = {
    "water": "water minigame",
    "fertilizer": "fertilizer minigame",
    "harvest": "harvest",
    "cooking": "cooking",
    "mine": "mine",
    "fishing": "fishing lake",
    "egg": "egg collecting",
    "shearing": "shearing",
}


def _counts(value, prefix=""):
    """Flat {path: number} of every numeric resource (nested dicts such as fish and crops included)."""
    out = {}
    if isinstance(value, dict):
        for k, v in value.items():
            out.update(_counts(v, f"{prefix}{k}."))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        out[prefix.rstrip(".")] = value
    return out


class MinigameSession:
    """One participant at a time; every call is serialized by a lock (the HTTP server is threaded)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.engine = None
        self.key = None
        self.page = None
        self.before = {}
        self.tmp = None
        self.done = False

    def start(self, key):
        from engine.config import load_config
        from engine.core.engine import GameEngine
        from engine.tools import tactile_audit
        if key not in SCENARIOS:
            raise KeyError(key)
        with self.lock:
            self._close()
            self.tmp = tempfile.mkdtemp(prefix="usertest2-")
            e = GameEngine(load_config("game"), save_dir=self.tmp)
            random.seed()
            # Tools the participant would have bought first.
            e.resources["pickaxe"] = max(1, e.resources.get("pickaxe", 0))
            e.resources["fishing_rod"] = 1
            dict(tactile_audit.scenarios())[SCENARIOS[key]](e)
            e.render()   # set_page alone leaves the previous picture on pages that are not live (mine, lake)
            self.engine, self.key, self.page, self.done = e, key, e.current_page, False
            self.before = _counts(copy.deepcopy(e.resources))
            return self._reply(e.response(tts=e.get_page_name(e.current_page)))

    def pointer(self, kind, x, y):
        with self.lock:
            e = self._require()
            handler = {"move": e.pointer_move, "down": e.pointer_down, "drag": e.pointer_drag,
                       "up": e.pointer_up}[kind]
            return self._reply(handler(float(x), float(y)))

    def tick(self):
        """Fading pins and delayed completions advance with time (the game client polls the same way)."""
        with self.lock:
            return self._reply(self._require().visual_tick())

    def stop(self):
        with self.lock:
            self._close()
        return {"stopped": True}

    def _require(self):
        if self.engine is None:
            raise LookupError("no minigame running")
        return self.engine

    def _reply(self, response):
        e = self.engine
        if not self.done:
            after = _counts(e.resources)
            gained = any(after.get(k, 0) > v for k, v in self.before.items()) or any(k not in self.before and v > 0 for k, v in after.items())
            self.done = e.current_page != self.page or gained
        state = response.get("state") or e.get_state()
        state.pop("spectator", None)   # the visual companion's data: not used by the test page
        return {"tts": response.get("tts"), "sfx": response.get("sfx"),
                "sound_events": response.get("sound_events", []), "state": state,
                "tts_after_sound": response.get("tts_after_sound"), "tts_delay_ms": response.get("tts_delay_ms"),
                "minigame": self.key, "start_page": self.page, "done": self.done}

    def _close(self):
        self.engine = None
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)
            self.tmp = None


def feature_sounds_script():
    """window.DOTDEW_FEATURE_SOUNDS for engine/web/core/game-audio.js (what the game page inlines)."""
    import json
    import tempfile as _tf
    from engine.config import load_config
    from engine.core.engine import GameEngine
    from engine.server.features import sound_urls
    with _tf.TemporaryDirectory() as tmp:
        urls = sound_urls(GameEngine(load_config("game"), save_dir=tmp).registry)
    return f"window.DOTDEW_FEATURE_SOUNDS={json.dumps(urls)};\n"
