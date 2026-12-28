"""The conversation agent: kitchen commands here, timers to Home Assistant, the rest to the chef."""

from __future__ import annotations

import asyncio
import datetime as dt
from collections.abc import AsyncGenerator
from dataclasses import replace
from typing import TYPE_CHECKING

from homeassistant.components import conversation
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent, llm
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .kitchen import Answer, Kitchen, KitchenConfigEntry, KitchenError, Meal
from .speech import (
    MEALS,
    Command,
    find_dishes,
    lang,
    listed,
    meal_word,
    moves,
    say,
    understand,
)

if TYPE_CHECKING:
    from hassil.recognize import RecognizeResult

TIMER_INTENTS = {
    intent.INTENT_START_TIMER,
    intent.INTENT_CANCEL_TIMER,
    intent.INTENT_CANCEL_ALL_TIMERS,
    intent.INTENT_INCREASE_TIMER,
    intent.INTENT_DECREASE_TIMER,
    intent.INTENT_PAUSE_TIMER,
    intent.INTENT_UNPAUSE_TIMER,
    intent.INTENT_TIMER_STATUS,
}
# Nothing tells an agent that the microphone closed again, so a chef's question is open for the
# time it takes to read it out and this long after.
QUESTION_OPEN = 45
CHARACTERS_A_SECOND = 12


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KitchenConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the kitchen's agent."""
    async_add_entities([KitchenAgent(entry.runtime_data)])


class KitchenAgent(conversation.ConversationEntity):
    """Hears the kitchen."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supports_streaming = True

    def __init__(self, kitchen: Kitchen) -> None:
        """One agent per kitchen."""
        entry = kitchen.config_entry
        self.kitchen = kitchen
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="SuperMealPlanner Kitchen",
            manufacturer="SuperMealPlanner",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def supported_languages(self) -> list[str]:
        """The languages the commands are in."""
        return ["en", "es"]

    async def _async_handle_message(
        self,
        user_input: conversation.ConversationInput,
        chat_log: conversation.ChatLog,
    ) -> conversation.ConversationResult:
        """Try the chef's open question, the kitchen commands, the timers and then the chef."""
        language = lang(user_input.language)
        if not user_input.text.strip(" /"):
            return self._done(user_input, chat_log, "")  # the microphone heard nothing
        asked = self._question_open(chat_log.conversation_id)
        if not asked or (self.kitchen.recipe and moves(user_input.text, language)):
            if said := await self._command(user_input.text, language):
                result = self._done(user_input, chat_log, said)
                if asked and self.kitchen.answer:  # "repeat" read the question out again
                    self._listen(result, chat_log.conversation_id)
                return result
            # Only the timer sentences, by the agent that owns them. The input goes on as it came,
            # so the timer starts on the device that heard it.
            if response := await conversation.async_handle_intents(
                self.hass, user_input, chat_log, intent_filter=_not_a_timer
            ):
                said = response.speech.get("plain", {}).get("speech", "")
                return self._done(user_input, chat_log, said, response)
        return await self._ask_chef(user_input, chat_log, language)

    # ---------------------------------------------------------------- the chef
    def _question_open(self, conversation_id: str) -> bool:
        """Whether the chef asked something in this conversation and is waiting. Asked once."""
        now = dt_util.utcnow()
        questions = self.kitchen.questions
        for key in [key for key, until in questions.items() if until < now]:
            del questions[key]
        return questions.pop(conversation_id, None) is not None

    async def _ask_chef(
        self,
        user_input: conversation.ConversationInput,
        chat_log: conversation.ChatLog,
        language: str,
    ) -> conversation.ConversationResult:
        """Send it to the chef and read the answer out, listening again after a question."""
        task = self.kitchen.ask(user_input.text, language)
        async for _ in chat_log.async_add_delta_content_stream(
            self.entity_id, _chef_turn(task, user_input.text, language)
        ):
            pass
        # Home Assistant listens again when the last thing said ends in a question
        result = conversation.async_get_result_from_chat_log(user_input, chat_log)
        if result.continue_conversation:
            self._listen(result, chat_log.conversation_id)
        return result

    def _listen(self, result: conversation.ConversationResult, conversation_id: str) -> None:
        """The chef's question was read out: open the microphone and wait for the answer."""
        result.continue_conversation = True
        spoken = len(result.response.speech["plain"]["speech"]) / CHARACTERS_A_SECOND
        self.kitchen.questions[conversation_id] = dt_util.utcnow() + dt.timedelta(
            seconds=QUESTION_OPEN + spoken
        )

    def _done(
        self,
        user_input: conversation.ConversationInput,
        chat_log: conversation.ChatLog,
        said: str,
        response: intent.IntentResponse | None = None,
    ) -> conversation.ConversationResult:
        """A reply that ends the conversation: the microphone stays closed."""
        chat_log.async_add_assistant_content_without_tools(
            conversation.AssistantContent(agent_id=self.entity_id, content=said)
        )
        if response is None:
            response = intent.IntentResponse(language=user_input.language)
            response.async_set_speech(said)
        return conversation.ConversationResult(
            response=response, conversation_id=chat_log.conversation_id
        )

    # ---------------------------------------------------------------- the kitchen commands
    async def _command(self, text: str, language: str) -> str | None:
        """Do a kitchen command and return what to say, or None when it is not one."""
        if (command := understand(text, language)) is None:
            return None
        kitchen = self.kitchen
        try:
            match command.action:
                case "cook":
                    return await self._cook(command.dish, language)
                case "menu":
                    return self._menu(command, language)
                case "tasks":
                    return self._tasks(language)
                case "ingredients":
                    return self._ingredients(language)
                case "repeat":
                    if kitchen.answer and kitchen.answer["text"]:
                        return kitchen.answer["text"]
                case "back" if kitchen.answer:
                    await kitchen.async_command("dismiss")
                    if kitchen.recipe is None:
                        return say(language, "okay")
                case "back":
                    await kitchen.async_command("previous")
                case "home" | "dismiss":
                    await kitchen.async_command(command.action)
                    return say(language, "okay")
                case _:
                    await kitchen.async_command(command.action, step=command.step)
            return self._step(language)
        except KitchenError as err:
            total = len(kitchen.recipe["steps"]) if kitchen.recipe else 0
            return say(language, err.key, total=total)

    def _step(self, language: str) -> str:
        """The step that is open."""
        if (recipe := self.kitchen.recipe) is None:
            raise KitchenError("no_recipe")
        if not recipe["steps"]:
            raise KitchenError("no_steps")
        n = recipe["step"]
        return say(language, "step", n=n + 1, total=len(recipe["steps"]), text=recipe["steps"][n])

    async def _cook(self, said: str, language: str) -> str | None:
        """Open the dish of today that was named. None when it is not one: the chef may know."""
        kitchen = self.kitchen
        dishes = kitchen.data.dishes if kitchen.fresh else {}
        word = meal_word(said, language)
        meal = self._meal(word) if word else None
        # "salad" is a meal and also a word in the names of dishes
        found = find_dishes(said, dishes) if meal is None or word == "side" else []
        if meal and not found:
            found = list(dict.fromkeys(d["recipe"] for d in meal.dishes))
        if not found:
            return None
        if len(found) > 1:
            return say(language, "which", dishes=listed(language, (dishes[x] for x in found)))
        await kitchen.async_command("cook", recipe=found[0])
        name = dishes[found[0]]
        if kitchen.recipe is None or kitchen.recipe["recipe"] != found[0]:
            return say(language, "okay")  # a tap or another voice moved on meanwhile
        if not kitchen.recipe["steps"]:
            return f"{name}. {say(language, 'no_steps')}"
        return f"{name}. {self._step(language)}"

    def _meal(self, word: str) -> Meal | None:
        meal = next((m for m in self.kitchen.data.meals if word in m.ids), None)
        if meal and word == "side":
            return replace(meal, ids=("side",), dishes=self.kitchen.data.side)
        return meal

    def _menu(self, command: Command, language: str) -> str:
        """What is for a meal, or for every meal still to come."""
        kitchen = self.kitchen
        if not kitchen.fresh:
            raise KitchenError("unavailable")
        if command.meal is None:
            meals = kitchen.meals_left
            if not meals:
                return say(language, "no_more_meals")
        elif meal := self._meal(command.meal):
            meals = [meal]
        else:
            return say(language, "nobody" if command.meal in kitchen.data.away else "no_meal")
        return " ".join(
            say(
                language,
                "meal",
                meal=MEALS[language].get(meal.ids[0], meal.ids[0]),
                dishes=listed(language, (d["name"] for d in meal.dishes)),
            )
            for meal in meals
        )

    def _tasks(self, language: str) -> str:
        if not self.kitchen.fresh:
            raise KitchenError("unavailable")
        if not (tasks := self.kitchen.data.tasks):
            return say(language, "no_tasks")
        items = [
            say(language, "task", at=task["at"], text=task["text"].rstrip(". ")) for task in tasks
        ]
        return say(language, "tasks", items="; ".join(items))

    def _ingredients(self, language: str) -> str:
        if (recipe := self.kitchen.recipe) is None:
            raise KitchenError("no_recipe")
        if not recipe["ingredients"]:
            raise KitchenError("no_ingredients")
        items = listed(language, recipe["ingredients"])
        return say(language, "ingredients", items=items.replace("≈ ", ""))


def _not_a_timer(result: RecognizeResult) -> bool:
    """Leave out what is not a timer, and "turn it off in ten minutes", which is a command."""
    return result.intent.name not in TIMER_INTENTS or "conversation_command" in result.entities


async def _chef_turn(
    task: asyncio.Task[Answer], question: str, language: str
) -> AsyncGenerator[
    conversation.AssistantContentDeltaDict | conversation.ToolResultContentDeltaDict
]:
    """Say "One moment" now and the answer when it is there.

    They are two messages, so a voice that cannot stream reads only the answer. Home Assistant
    starts speaking a short text at once when a tool call follows it, and the blank line is what
    makes a streaming voice speak the first sentence without waiting for the second.
    """
    yield {"role": "assistant", "content": f"{say(language, 'one_moment')}\n\n"}
    call = llm.ToolInput(tool_name="ask_chef", tool_args={"question": question}, external=True)
    yield {"tool_calls": [call]}
    try:
        answer = await asyncio.shield(task)
    except asyncio.CancelledError:
        if not task.cancelled():
            raise  # the pipeline was interrupted, not the chef
        answer = Answer(False, say(language, "down"))
    yield {
        "role": "tool_result",
        "tool_call_id": call.id,
        "tool_name": call.tool_name,
        "result": llm.ToolResult(data={"text": answer.text}, error=not answer.ok),
    }
    yield {"role": "assistant", "content": answer.text}
