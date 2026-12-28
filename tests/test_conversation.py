"""Who answers what: the chef's open question, the kitchen, the timers, the chef."""

import asyncio
from collections.abc import AsyncGenerator
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import freezegun.api
import pytest
from homeassistant.components import conversation, tts
from homeassistant.components.intent import TimerEventType, async_register_timer_handler
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.supermealplanner_kitchen.speech import WORDS

from .conftest import AGENT, FakeServer, meal


@pytest.fixture(autouse=True)
async def _timeouts_run_out(evening: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Freeze the wall clock only: a frozen event loop would wait for ever."""
    monkeypatch.setattr(asyncio.get_running_loop(), "time", freezegun.api.real_monotonic)


class Voice:
    """One device talking to the agent, keeping its conversation."""

    def __init__(self, hass: HomeAssistant, language: str = "en") -> None:
        self.hass = hass
        self.language = language
        self.conversation_id: str | None = None
        self.listening = False

    async def say(self, text: str, **where: str) -> str:
        result = await conversation.async_converse(
            self.hass,
            text,
            self.conversation_id,
            Context(),
            language=self.language,
            agent_id=AGENT,
            **where,
        )
        self.conversation_id = result.conversation_id
        self.listening = result.continue_conversation
        return result.response.speech["plain"]["speech"]


@pytest.fixture
def voice(hass: HomeAssistant, entry: MockConfigEntry) -> Voice:
    return Voice(hass)


async def test_cooking_by_voice(voice: Voice, kitchen: Any, server: FakeServer) -> None:
    said = await voice.say("Cook the baked hakes")
    assert said == "Baked hake. Step 1 of 3. Heat the oven."
    assert kitchen.state["view"] == "cook"
    assert kitchen.state["cook"]["ingredients"][0] == "Baked hake 400 g (≈ 2 pieces)"
    assert await voice.say("Next!") == "Step 2 of 3. Slice the potatoes."
    assert await voice.say("repeat that") == "Step 2 of 3. Slice the potatoes."
    assert await voice.say("ingredients") == ("You need: Baked hake 400 g (2 pieces) and Salt 2 g.")
    assert await voice.say("step three") == "Step 3 of 3. Bake it all."
    assert await voice.say("next") == "That was the last step."
    assert kitchen.state["cook"]["step"] == 2
    assert await voice.say("step 9") == "This recipe has 3 steps."
    assert kitchen.state["cook"]["step"] == 2
    assert await voice.say("back") == "Step 2 of 3. Slice the potatoes."
    assert await voice.say("previous step") == "Step 1 of 3. Heat the oven."
    assert await voice.say("go back") == "This is the first step."
    assert kitchen.state["cook"]["step"] == 0
    assert await voice.say("go home") == "Okay."
    assert kitchen.state["view"] == "idle"
    assert await voice.say("next") == WORDS["en"]["no_recipe"]
    assert not voice.listening
    assert server.asked == []


async def test_spanish(hass: HomeAssistant, entry: MockConfigEntry, server: FakeServer) -> None:
    voice = Voice(hass, "es-ES")
    assert await voice.say("¿Qué hay para cenar?") == "Cena: Baked hake y Tomato soup."
    assert await voice.say("¡Siguiente!") == WORDS["es"]["no_recipe"]
    assert await voice.say("¿Qué tengo que hacer hoy?") == (
        "Hoy: a las 20:00, Take the chicken out of the freezer."
    )
    assert server.asked == []


async def test_the_day_by_voice(voice: Voice, kitchen: Any, server: FakeServer) -> None:
    assert await voice.say("What's for lunch?") == "Lunch: Lentil stew and Green salad."
    assert await voice.say("What's the menu?") == "Dinner: Baked hake and Tomato soup."
    assert await voice.say("today's tasks") == (
        "Today: at 20:00, Take the chicken out of the freezer."
    )
    assert await voice.say("what is for snack") == WORDS["en"]["no_meal"]
    server.meals[-1] = meal("dinner", "hake-bake", away={"alex": "out", "sam": "out"}, nobody=True)
    await kitchen.async_refresh()
    assert await voice.say("what's for dinner") == WORDS["en"]["nobody"]
    assert server.asked == []


async def test_two_dishes_match(voice: Voice, kitchen: Any, server: FakeServer) -> None:
    said = await voice.say("cook dinner")
    assert said == "Today there is Baked hake and Tomato soup. Say cook and the full name."
    assert kitchen.state["cook"] is None
    assert not voice.listening
    assert server.asked == []


async def test_the_salad_is_not_the_whole_lunch(
    voice: Voice, kitchen: Any, server: FakeServer
) -> None:
    assert await voice.say("What's for salad?") == "Salad: Green salad."
    assert (await voice.say("cook the salad")).startswith("Green salad.")
    assert kitchen.state["cook"]["name"] == "Green salad"
    assert server.asked == []


@pytest.mark.parametrize("said", ["", "  ", "/"])
async def test_nothing_heard(voice: Voice, kitchen: Any, server: FakeServer, said: str) -> None:
    await kitchen.async_command("cook", recipe="hake-bake")
    assert await voice.say(said) == ""
    assert kitchen.state["view"] == "cook"
    assert server.asked == []


async def test_a_dish_of_another_day_goes_to_the_chef(voice: Voice, server: FakeServer) -> None:
    await voice.say("cook something with fish")
    assert server.asked == ["cook something with fish"]


@pytest.mark.parametrize("said", ["Next week, can we have fish?", "No", "What about dessert?"])
async def test_everything_else_goes_to_the_chef(
    voice: Voice, kitchen: Any, server: FakeServer, said: str
) -> None:
    await kitchen.async_command("cook", recipe="hake-bake")
    assert await voice.say(said) == "Sure."
    assert not voice.listening
    assert server.asked == [said]
    assert kitchen.state["cook"]["step"] == 0
    assert kitchen.state["view"] == "answer"
    assert kitchen.state["answer"] == {"state": "done", "question": said, "text": "Sure."}
    assert await voice.say("back") == "Step 1 of 3. Heat the oven."
    assert kitchen.state["view"] == "cook"


async def test_an_open_question_goes_to_the_chef(voice: Voice, server: FakeServer) -> None:
    server.auto = ("done", "I can swap the hake for cod. Yes or no?")
    await voice.say("I have no hake")
    assert voice.listening
    await voice.say("no")
    assert voice.listening
    await voice.say("next")  # also a word that is a command at any other time
    assert server.asked == ["I have no hake", "no", "next"]
    server.auto = ("done", "Fine.")
    await voice.say("yes")
    assert not voice.listening
    assert await voice.say("next") == WORDS["en"]["no_recipe"]
    assert server.asked[-1] == "yes"


async def test_the_recipe_moves_with_a_question_open(
    voice: Voice, kitchen: Any, server: FakeServer
) -> None:
    question = "I can swap the hake for cod. Yes or no?"
    await kitchen.async_command("cook", recipe="hake-bake")
    server.auto = ("done", question)
    await voice.say("I have no hake")
    assert await voice.say("repeat") == question
    assert voice.listening
    await voice.say("go on")  # an answer: yes
    assert server.asked == ["I have no hake", "go on"]
    assert kitchen.state["cook"]["step"] == 0
    assert (await voice.say("next")).startswith("Step 2 of 3.")
    assert not voice.listening
    assert kitchen.state["view"] == "cook"
    assert server.asked == ["I have no hake", "go on"]


async def test_an_open_question_is_of_one_conversation_and_does_not_last(
    hass: HomeAssistant, voice: Voice, server: FakeServer, evening: Any
) -> None:
    server.auto = ("done", "Yes or no?")
    await voice.say("I have no hake")
    assert await Voice(hass).say("next") == WORDS["en"]["no_recipe"]
    evening.tick(timedelta(minutes=2))
    assert await voice.say("next") == WORDS["en"]["no_recipe"]
    assert server.asked == ["I have no hake"]


async def test_chef_timeout(voice: Voice, kitchen: Any, server: FakeServer) -> None:
    server.auto = None
    with patch("custom_components.supermealplanner_kitchen.kitchen.BUDGET", 0.1):
        assert await voice.say("Can I use cod?") == WORDS["en"]["slow"]
    assert kitchen.state["answer"]["state"] == "failed"
    assert kitchen.state["answer"]["text"] == WORDS["en"]["slow"]
    assert not voice.listening


async def test_chef_fails_or_is_unreachable(voice: Voice, kitchen: Any, server: FakeServer) -> None:
    server.auto = ("failed", "I could not answer that.")
    assert await voice.say("Can I use cod?") == "I could not answer that."
    assert kitchen.state["answer"]["state"] == "failed"
    server.down = True
    assert await voice.say("Can I use cod?") == WORDS["en"]["down"]
    assert await voice.say("cook the hake") == WORDS["en"]["unavailable"]


async def test_chef_after_the_token_is_revoked(
    hass: HomeAssistant, voice: Voice, server: FakeServer
) -> None:
    server.token = "another"
    assert await voice.say("Can I use cod?") == WORDS["en"]["unpaired"]
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]


async def _asked(server: FakeServer, text: str) -> None:
    async with asyncio.timeout(5):
        while text not in server.answers:
            await asyncio.sleep(0.01)


async def test_answers_out_of_order(
    hass: HomeAssistant, entry: MockConfigEntry, kitchen: Any, server: FakeServer
) -> None:
    server.auto = None
    first = hass.async_create_task(Voice(hass).say("first question"))
    await _asked(server, "first question")
    assert kitchen.state["answer"]["state"] == "thinking"
    second = hass.async_create_task(Voice(hass).say("second question"))
    await _asked(server, "second question")
    server.answers["second question"].set_result(("done", "Second."))
    assert await second == "Second."
    server.answers["first question"].set_result(("done", "First."))
    assert await first == "First."  # each device hears its own answer
    assert kitchen.state["answer"] == {
        "state": "done",
        "question": "second question",
        "text": "Second.",
    }


async def test_a_dismissed_question_does_not_come_back(
    hass: HomeAssistant, voice: Voice, kitchen: Any, server: FakeServer
) -> None:
    server.auto = None
    asking = hass.async_create_task(voice.say("Can I use cod?"))
    await _asked(server, "Can I use cod?")
    await kitchen.async_command("dismiss")
    server.answers["Can I use cod?"].set_result(("done", "Yes."))
    assert await asking == "Yes."
    assert kitchen.state["answer"] is None


async def test_an_interrupted_voice_leaves_the_answer_on_screen(
    hass: HomeAssistant, voice: Voice, kitchen: Any, server: FakeServer
) -> None:
    server.auto = None
    asking = hass.async_create_task(voice.say("Can I use cod?"))
    await _asked(server, "Can I use cod?")
    asking.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asking
    server.answers["Can I use cod?"].set_result(("done", "Yes."))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert kitchen.state["answer"]["text"] == "Yes."


@pytest.mark.parametrize(
    ("language", "start", "seconds", "status", "cancel"),
    [
        (
            "en",
            "Set a timer for ten minutes",
            600,
            "How much time is left on the timer?",
            "Cancel the timer",
        ),
        (
            "en",
            "Set a 5 minute timer for pasta",
            300,
            "How much time is left on the timer?",
            "Cancel the timer",
        ),
        (
            "es",
            "Pon un temporizador de 10 minutos",
            600,
            "¿Cuánto tiempo queda para el temporizador?",
            "Cancela el temporizador",
        ),
    ],
)
async def test_timers_ring_on_the_device_that_heard(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    server: FakeServer,
    language: str,
    start: str,
    seconds: int,
    status: str,
    cancel: str,
) -> None:
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("test", "kitchen phone")}
    )
    events = []
    unregister = async_register_timer_handler(
        hass, device.id, lambda event, timer: events.append((event, timer))
    )
    voice = Voice(hass, language)
    said = await voice.say(start, device_id=device.id)
    assert said
    assert not voice.listening
    ((event, timer),) = events
    assert event is TimerEventType.STARTED
    assert (timer.device_id, timer.seconds) == (device.id, seconds)
    assert await voice.say(status, device_id=device.id)
    assert server.asked == []
    await voice.say(cancel, device_id=device.id)
    assert server.asked == []
    assert events[-1][0] is TimerEventType.CANCELLED
    unregister()


async def test_only_timers_go_to_home_assistant(
    hass: HomeAssistant, voice: Voice, server: FakeServer
) -> None:
    hass.states.async_set("light.kitchen", "on", {"friendly_name": "Kitchen light"})
    await voice.say("turn off the kitchen light")
    await voice.say("turn off the kitchen light in 5 minutes")
    assert len(server.asked) == 2


class StreamingVoice(tts.TextToSpeechEntity):
    """A voice that writes down when each piece of text reaches it."""

    _attr_name = "Fake voice"
    _attr_default_language = "en"
    _attr_supported_languages = ["en"]  # noqa: RUF012

    def __init__(self, streams: bool) -> None:
        self.streams = streams
        self.heard: list[str] = []
        self.first = asyncio.Event()

    def async_supports_streaming_input(self) -> bool:
        return self.streams

    async def async_get_tts_audio(self, message: str, language: str, options: Any) -> Any:
        self.heard.append(message)
        return "mp3", b"audio"

    async def async_stream_tts_audio(self, request: tts.TTSAudioRequest) -> tts.TTSAudioResponse:
        async def audio() -> AsyncGenerator[bytes]:
            async for text in request.message_gen:
                self.heard.append(text)
                self.first.set()
                yield b"audio"

        return tts.TTSAudioResponse("mp3", audio())


@pytest.mark.parametrize("streams", [True, False])
async def test_one_moment_is_spoken_while_the_chef_thinks(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    server: FakeServer,
    hass_ws_client: WebSocketGenerator,
    hass_client: Any,
    tmp_path: Path,
    streams: bool,
) -> None:
    """Through Home Assistant's own pipeline, with a voice that can stream and one that cannot."""
    server.auto = None
    hass.config.config_dir = str(tmp_path)  # or the audio of an earlier run is read from its cache
    assert await async_setup_component(hass, "tts", {})
    assert await async_setup_component(hass, "assist_pipeline", {})
    voice = StreamingVoice(streams)
    await hass.data[tts.DATA_COMPONENT].async_add_entities([voice])
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "assist_pipeline/pipeline/create",
            "name": "Kitchen",
            "language": "en",
            "conversation_engine": AGENT,
            "conversation_language": "en",
            "stt_engine": None,
            "stt_language": None,
            "tts_engine": voice.entity_id,
            "tts_language": "en",
            "tts_voice": None,
            "wake_word_entity": None,
            "wake_word_id": None,
        }
    )
    created = await client.receive_json()
    assert created["success"], created
    await client.send_json_auto_id(
        {
            "type": "assist_pipeline/run",
            "pipeline": created["result"]["id"],
            "start_stage": "intent",
            "end_stage": "tts",
            "input": {"text": "Can I use cod?"},
        }
    )
    http = await hass_client()
    events = {}
    fetching = None
    async with asyncio.timeout(10):
        while "run-end" not in events:
            message = await client.receive_json()
            if message["type"] != "event":
                assert message["success"], message
                continue
            event = message["event"]
            events[event["type"]] = event["data"]
            if event["type"] == "run-start":
                url = event["data"]["tts_output"]["url"]
                fetching = hass.async_create_task(http.get(url))
            if event["type"] == "intent-start":
                await _asked(server, "Can I use cod?")
                if streams:
                    await voice.first.wait()  # before the chef has said anything
                    assert "".join(voice.heard) == "One moment.\n\n"
                server.answers["Can I use cod?"].set_result(("done", "Yes. Shall I note it?"))
        assert await (await fetching).read()
    output = events["intent-end"]["intent_output"]
    assert output["continue_conversation"] is True
    assert output["response"]["speech"]["plain"]["speech"] == "Yes. Shall I note it?"
    if streams:
        assert "".join(voice.heard).split() == "One moment. Yes. Shall I note it?".split()
    else:
        assert voice.heard == ["Yes. Shall I note it?"]
