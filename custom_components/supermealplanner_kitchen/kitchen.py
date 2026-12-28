"""The one state of a kitchen: what the server said, which recipe and step is open, the answer."""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
from dataclasses import dataclass, replace
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import ApiError, Client, Slow
from .const import DOMAIN, signal_state
from .speech import MEALS, find_dishes, lang, meal_word, say

_LOGGER = logging.getLogger(__name__)

INTERVAL = dt.timedelta(minutes=5)
BUDGET = 120  # seconds we wait for the chef; Home Assistant's own pipeline allows 300
MIDNIGHT = "24:00"

type KitchenConfigEntry = ConfigEntry[Kitchen]


class KitchenError(Exception):
    """An action that cannot be done. `key` is a sentence of speech.py and the websocket's code."""

    def __init__(self, key: str) -> None:
        """Keep the reason."""
        super().__init__(key)
        self.key = key


@dataclass(frozen=True)
class Meal:
    """What is eaten at home in the same hours: lunch and its salad are one."""

    ids: tuple[str, ...]
    starts: str
    ends: str
    dishes: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class Menu:
    """What one refresh read."""

    date: str
    zone: ZoneInfo
    language: str
    meals: tuple[Meal, ...]
    side: tuple[dict[str, Any], ...]  # the salad alone, which shares lunch's hours
    away: frozenset[str]  # meals on the menu that nobody eats at home
    dishes: dict[str, str]  # every dish of the day, eaten at home or not: id and name
    tasks: tuple[dict[str, Any], ...]

    def meal(self, word: str) -> Meal | None:
        """The meal with this id."""
        meal = next((m for m in self.meals if word in m.ids), None)
        return replace(meal, ids=("side",), dishes=self.side) if meal and word == "side" else meal


@dataclass(frozen=True)
class Answer:
    """How the chef answered."""

    ok: bool
    text: str


def _for_guests(dish: dict[str, Any]) -> bool:
    """Whether more is cooked than the household's plates: guests have no plate by name."""
    plates = sum(plate["factor"] for plate in dish["plates"])
    return dish["total"]["factor"] > plates + 0.01


def read_menu(
    date: str, zone: ZoneInfo, language: str, day: dict[str, Any], tasks: dict[str, Any]
) -> Menu:
    """Turn the API's answers into what the kitchen shows."""
    slots: dict[tuple[str, str], tuple[list[str], list[dict[str, Any]]]] = {}
    away = set()
    names: dict[str, str] = {}
    side: tuple[dict[str, Any], ...] = ()
    for meal in day["meals"]:
        for dish in meal["dishes"]:
            names[dish["recipe"]["id"]] = dish["recipe"]["name"]
        eating = {p["person"] for dish in meal["dishes"] for p in dish["plates"]}
        # `nobody` is everyone out and no guests; a packed portion has a plate but is not eaten here
        packed = eating and eating <= set(meal.get("away", {}))
        if meal.get("nobody") or (packed and not any(map(_for_guests, meal["dishes"]))):
            away.add(meal["meal"])
            continue
        ids, dishes = slots.setdefault((meal["hours"]["from"], meal["hours"]["until"]), ([], []))
        ids.append(meal["meal"])
        here = [
            {
                "recipe": dish["recipe"]["id"],
                "name": dish["recipe"]["name"],
                "plates": [
                    {key: plate[key] for key in ("person", "name", "kcal", "lines")}
                    for plate in dish["plates"]
                ],
            }
            for dish in meal["dishes"]
        ]
        dishes += here
        if meal["meal"] == "side":
            side = tuple(here)
    return Menu(
        date=date,
        zone=zone,
        language=language,
        meals=tuple(
            Meal(tuple(ids), starts, ends, tuple(dishes))
            for (starts, ends), (ids, dishes) in sorted(slots.items())
        ),
        side=side,
        away=frozenset(away),
        dishes=names,
        tasks=tuple(
            {key: task[key] for key in ("at", "kind", "text")}
            for x in tasks["days"]
            if x["day"] == date
            for task in x["tasks"]
        ),
    )


class Kitchen(DataUpdateCoordinator[Menu]):
    """Reads the day, and holds the view that every panel and voice share."""

    config_entry: KitchenConfigEntry

    def __init__(self, hass: HomeAssistant, entry: KitchenConfigEntry, client: Client) -> None:
        """Start idle, with nothing read."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=INTERVAL)
        self.client = client
        self.recipe: dict[str, Any] | None = None  # the state's `cook`
        self.answer: dict[str, Any] | None = None  # the state's `answer`
        self.questions: dict[str, dt.datetime] = {}  # conversation: until when the chef waits
        self._opening: object | None = None  # the last recipe asked for and not here yet
        self._sent: dict[str, Any] | None = None
        self._closed = False
        self._unsub_clock: CALLBACK_TYPE | None = None

    # ---------------------------------------------------------------- the server
    async def _async_update_data(self) -> Menu:
        """Read the household's day. A failure keeps the last one."""
        try:
            meta = await self.client.meta()
            zone = await dt_util.async_get_time_zone(meta["timezone"])
            if zone is None:
                raise UpdateFailed("the server's timezone is unknown")
            date = dt_util.now(zone).date().isoformat()
            day, tasks = await asyncio.gather(self.client.day(date), self.client.tasks(date))
            return read_menu(date, zone, lang(meta["locale"]), day, tasks)
        except ApiError as err:
            if err.status == 401:
                raise ConfigEntryAuthFailed("this device is no longer paired") from err
            raise UpdateFailed(str(err)) from err
        except (KeyError, TypeError) as err:
            raise UpdateFailed(f"unexpected answer from the server: {err!r}") from err

    @callback
    def start(self) -> None:
        """Follow the refreshes and the clock until the entry unloads."""
        self.config_entry.async_on_unload(self.async_add_listener(self._refreshed))
        self.config_entry.async_on_unload(self._close)
        self._refreshed()

    @callback
    def _refreshed(self) -> None:
        self._follow_clock()
        self._push()

    @callback
    def _close(self) -> None:
        """Tell the open panels that nothing is behind them until the entry is back."""
        self._closed = True
        if self._unsub_clock:
            self._unsub_clock()
            self._unsub_clock = None
        self._push()

    @callback
    def _follow_clock(self) -> None:
        """Wake up when the current meal ends, or at midnight."""
        if self._unsub_clock:
            self._unsub_clock()
        now = dt_util.now(self.data.zone)
        meal = self.meal
        hour, minute = map(int, (meal.ends if meal else MIDNIGHT).split(":"))
        date = now.date() + dt.timedelta(days=hour // 24)
        end = dt.datetime.combine(date, dt.time(hour % 24, minute), self.data.zone)
        self._unsub_clock = async_track_point_in_utc_time(
            self.hass, self._meal_over, dt_util.as_utc(end)
        )

    @callback
    def _meal_over(self, _now: dt.datetime) -> None:
        self._unsub_clock = None
        self._refreshed()
        self._refresh_soon()

    @callback
    def _refresh_soon(self) -> None:
        self.config_entry.async_create_background_task(
            self.hass, self.async_request_refresh(), f"{DOMAIN} refresh"
        )

    # ---------------------------------------------------------------- the state
    @property
    def fresh(self) -> bool:
        """Whether what we hold is today's: yesterday's dinner is never shown as tonight's."""
        return self.data.date == dt_util.now(self.data.zone).date().isoformat()

    @property
    def meals_left(self) -> list[Meal]:
        """Today's meals at home that are not over, the current one first."""
        clock = dt_util.now(self.data.zone).strftime("%H:%M")
        return [m for m in self.data.meals if m.ends > clock] if self.fresh else []

    @property
    def meal(self) -> Meal | None:
        """The meal of the moment, or else the next one."""
        return next(iter(self.meals_left), None)

    def find(self, said: str, language: str) -> list[str]:
        """The recipes that "cook ..." may mean: a whole meal of today or the name of a dish."""
        if not self.fresh:
            return []
        word = meal_word(said, language)
        if word and (meal := self.data.meal(word)):
            return list(dict.fromkeys(dish["recipe"] for dish in meal.dishes))
        return find_dishes(said, self.data.dishes, language)

    @property
    def state(self) -> dict[str, Any]:
        """The state as docs/how-it-works.md writes it."""
        meal = self.meal
        language = self.data.language
        return {
            "v": 1,
            "entry_id": self.config_entry.entry_id,
            "language": language,
            "online": self.last_update_success and not self._closed,
            "view": "answer" if self.answer else "cook" if self.recipe else "idle",
            "today": {
                "date": self.data.date,
                "meal": meal
                and {
                    "id": meal.ids[0],
                    "name": MEALS[language].get(meal.ids[0], meal.ids[0]),
                    "from": meal.starts,
                    "until": meal.ends,
                    "dishes": list(meal.dishes),
                    "say": next(
                        (
                            dish["name"]
                            for dish in meal.dishes
                            if self.find(dish["name"], language) == [dish["recipe"]]
                        ),
                        None,
                    ),
                },
                "tasks": list(self.data.tasks) if self.fresh else [],
            },
            "cook": self.recipe,
            "answer": self.answer,
        }

    @callback
    def _push(self) -> None:
        if (state := self.state) != self._sent:
            self._sent = state
            async_dispatcher_send(self.hass, signal_state(self.config_entry.entry_id), state)

    # ---------------------------------------------------------------- what voice and panel do
    async def async_command(
        self, action: str, recipe: str | None = None, step: int | None = None
    ) -> None:
        """Do one action and tell every panel, or raise KitchenError and change nothing."""
        if action == "cook":
            if not recipe:
                raise KitchenError("not_found")
            await self._cook(recipe)
        elif action == "home":
            self._opening = self.recipe = self.answer = None
        elif action == "dismiss":
            self.answer = None
        else:
            self._go(action, step)
        self._push()

    def _go(self, action: str, step: int | None) -> None:
        if self.recipe is None:
            raise KitchenError("no_recipe")
        last = len(self.recipe["steps"]) - 1
        here = self.recipe["step"]
        if last < 0:
            raise KitchenError("no_steps")
        if action == "next":
            step = here + 1
            if step > last:
                raise KitchenError("last_step")
        elif action == "previous":
            step = here - 1
            if step < 0:
                raise KitchenError("first_step")
        elif step is None or not 0 <= step <= last:
            raise KitchenError("no_step")
        self._opening = self.answer = None
        self.recipe = {**self.recipe, "step": step}

    async def _cook(self, recipe: str) -> None:
        """Open a recipe at its first step, unless something else was opened meanwhile."""
        self._opening = asked = object()
        answer = self.answer
        try:
            got = await self.client.recipe(recipe, self.data.date)
            opened = {
                "recipe": got["recipe"]["id"],
                "name": got["recipe"]["name"],
                "step": 0,
                "steps": list(got["recipe"]["steps"]),
                "ingredients": list(got["total"]["lines"]),
            }
        except ApiError as err:
            self._unpaired(err)
            raise KitchenError("not_found" if err.status == 404 else "unavailable") from err
        except (KeyError, TypeError) as err:
            raise KitchenError("unavailable") from err
        if self._opening is not asked:
            return
        self._opening = None
        self.recipe = opened
        if self.answer is answer:  # a question asked meanwhile stays on screen
            self.answer = None

    @callback
    def ask(self, question: str, language: str) -> asyncio.Task[Answer]:
        """Put a question to the chef and on every panel.

        The task belongs to the entry: when the voice pipeline is interrupted, the panel still
        gets its answer.
        """
        self.answer = asked = {"state": "thinking", "question": question, "text": ""}
        self._push()
        return self.config_entry.async_create_background_task(
            self.hass, self._ask(asked, question, language), f"{DOMAIN} chef"
        )

    async def _ask(self, asked: dict[str, Any], question: str, language: str) -> Answer:
        try:
            ok, text = await self.client.ask(question, BUDGET)
            ok = ok and bool(text)
            text = text or say(language, "down")
        except Slow:
            ok, text = False, say(language, "slow")
        except ApiError as err:
            self._unpaired(err)
            _LOGGER.warning("The chef could not be asked: %s", err)
            ok, text = False, say(language, "unpaired" if err.status == 401 else "down")
        if self.answer is asked:  # not dismissed, and no later question took its place
            self.answer = {**asked, "state": "done" if ok else "failed", "text": text}
            self._push()
        self._refresh_soon()  # the chef may have changed the menu
        return Answer(ok, text)

    def _unpaired(self, err: ApiError) -> None:
        if err.status == 401:
            self.config_entry.async_start_reauth(self.hass)
