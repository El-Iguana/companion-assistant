"""assistant_memory.fold on muninn's fold.drive: a turn too long for one pass is folded whole or
not at all, and its facts are extracted once (muninn 0.1.0a2, JotunheimPress/muninn#11)."""
import asyncio

from models.schema import AssistantMemory, CharacterCard, ChatMessage, ChatSession, Persona
from services import assistant_memory
from services.memory import fold_budget

CTX = 4096
LONG = " ".join(f"alpha{i}" for i in range(fold_budget(CTX) // 3))     # ~3 passes' worth


NOTES = ["The database backup runs Friday night", "Tom renews the domain in March",
         "Bill owes the printer invoice", "Nadia visits over Easter", "The router firmware is stale",
         "Lisa wants the quarterly report early", "The garage door sensor is flaky"]


class Kobold:
    """Answers note passes with a new note each; refuses the `fail_at`-th note pass."""
    def __init__(self, fail_at=None):
        self.notes_calls, self.extract_calls, self.fail_at = 0, 0, fail_at

    async def generate_answer(self, prompt, params):
        if "Durable items" in prompt:
            self.extract_calls += 1
            return "FACT: Brian keeps a server named Alpha"
        self.notes_calls += 1
        if self.notes_calls == self.fail_at:
            raise RuntimeError("KoboldCPP went away")
        return "NEW: " + NOTES[self.notes_calls - 1]


def _session():
    return ChatSession(character_id="c", persona_id="p", messages=[
        ChatMessage(role="user", content="The migration starts Monday."),
        ChatMessage(role="char", content="Noted."),
        ChatMessage(role="user", content=LONG),
        ChatMessage(role="char", content="Understood.")])


def _fold(k, mem, s, monkeypatch):
    monkeypatch.setattr(assistant_memory, "worth_reading", lambda turns: asyncio.sleep(0, turns))
    monkeypatch.setattr(assistant_memory, "lifetime", lambda t: asyncio.sleep(0, ("", "")))
    return asyncio.run(assistant_memory.fold(k, mem, s, CharacterCard(name="Mira"),
                                             Persona(name="Brian"), context_tokens=CTX))


def test_a_long_turn_is_folded_in_passes_and_its_facts_extracted_once(monkeypatch):
    k, mem, s = Kobold(), AssistantMemory(), _session()
    assert _fold(k, mem, s, monkeypatch)
    assert k.notes_calls >= 4                    # the short turn, then the long one in pieces
    assert k.extract_calls == 2                  # short turn, then LONG once (not per piece);
                                                 # the last unit holds no user turn
    assert mem.swept_sessions[s.id] == 4


def test_a_failed_piece_leaves_none_of_the_long_turn_behind(monkeypatch):
    k, mem, s = Kobold(fail_at=3), AssistantMemory(), _session()   # pass 1: short turn; 2-3: LONG
    assert _fold(k, mem, s, monkeypatch)
    assert mem.notes == [NOTES[0]]                                # piece 1 of LONG rolled back
    assert mem.swept_sessions[s.id] == 2                          # LONG still to fold
    assert k.extract_calls == 1                                   # only the committed unit's


def test_a_failure_in_the_first_turn_changes_nothing(monkeypatch):
    s = _session()
    s.messages = s.messages[2:]                                   # LONG is the first turn
    k, mem = Kobold(fail_at=2), AssistantMemory(notes=["Existing thread"])
    assert _fold(k, mem, s, monkeypatch) is False
    assert mem.notes == ["Existing thread"] and s.id not in mem.swept_sessions and not mem.facts
