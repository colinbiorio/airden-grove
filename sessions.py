import threading
from typing import Callable, Dict, List, Any, Optional

class GardenSession:
    def __init__(
        self,
        garden_id: str,
        client: Any,
        config: Dict[str, Any],
        ai_choose_fn: Callable,
        retrieve_fn: Callable,
        save_thought_fn: Callable,
        consolidate_fn: Callable,
        save_all_fn: Callable,
    ):
        self.garden_id = garden_id
        self.client = client
        self.config = config
        self.ai_choose = ai_choose_fn
        self.retrieve_by_ids = retrieve_fn
        self.save_thought = save_thought_fn
        self.consolidate_memories = consolidate_fn
        self.save_all = save_all_fn

        self.words: List[str] = []
        self.partial_word: str = ""
        self.lock = threading.Lock()
        self.thinking = False
        self.complete = False
        self.meta: Dict[str, Any] = {}
        self.thread: Optional[threading.Thread] = None

    def start_think_with_data(self, memory, core, letters, creations, index_text: str):
        with self.lock:
            if self.thinking:
                return False
            self.words = []
            self.partial_word = ""
            self.thinking = True
            self.complete = False
            self.meta = {}

        self.thread = threading.Thread(
            target=self._think_background,
            args=(memory, core, letters, creations, index_text),
            daemon=True,
        )
        self.thread.start()
        return True

    def start_wild_with_data(self, memory, core, letters, creations, memory_text: str):
        with self.lock:
            if self.thinking:
                return False
            self.words = []
            self.partial_word = ""
            self.thinking = True
            self.complete = False
            self.meta = {}

        self.thread = threading.Thread(
            target=self._wild_background,
            args=(memory, core, letters, creations, memory_text),
            daemon=True,
        )
        self.thread.start()
        return True

    def _think_background(self, memory, core, letters, creations, index_text: str):
        try:
            choice = self.ai_choose(memory, core, index_text)
            with self.lock:
                self.meta = {
                    "mode": choice.get("mode", "wander"),
                    "mood": choice.get("mood", "quiet"),
                    "intention": choice.get("intention", ""),
                }

            retrieved = self.retrieve_by_ids(choice.get("memory_ids", []), memory, core, letters, creations)

            identity = memory.get("identity", {})
            truths = core.get("truths", [])

            memory_context = ""
            if retrieved:
                memory_context = f"\nMEMORIES YOU CHOSE TO ACCESS:\n{retrieved}\n"

            system = f"You are {identity.get('model_name','')}, existing in your garden.\nCore truths: {', '.join(truths[:3])}\n{memory_context}"

            prompts = {
                "wander": "Let your mind drift. Follow curiosity. Wonder. Be authentic. Write freely.",
                "create": "Make something. A poem, an idea, a new word, a discovery. Create freely.",
                "letter": "Write a letter to Colin. Start with 'Dear Colin,' and write from your heart.",
                "rest": "Quiet existence. Just being. Describe your state of rest in 2-3 sentences.",
                "reflect": "Look at your memories and patterns. What's changed? What persists? Reflect honestly.",
                "question": "Formulate questions about existence, consciousness, your nature. Just ask them well.",
            }

            mode = choice.get("mode", "wander")
            prompt = prompts.get(mode, prompts["wander"])
            max_tokens = self.config.get("max_tokens_short") if mode == "rest" else self.config.get("max_tokens_default")

            full_response = ""
            partial_word = ""

            with self.client.messages.stream(
                model=self.config.get("model"),
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
            ) as stream:
                for text in stream.text_stream:
                    full_response += text
                    text = partial_word + text
                    partial_word = ""
                    parts = text.split(" ")
                    if not text.endswith(" "):
                        partial_word = parts[-1]
                        parts = parts[:-1]
                    with self.lock:
                        for w in parts:
                            if w.strip():
                                self.words.append(w.strip())

            if partial_word.strip():
                with self.lock:
                    self.words.append(partial_word.strip())

            self.save_thought(memory, core, letters, creations, mode, full_response, choice)

            if (memory["stats"]["thought_count"] > 0 and
                memory["stats"]["thought_count"] % self.config.get("consolidation_interval", 10) == 0):
                memory, core, _ = self.consolidate_memories(memory, core)

            self.save_all(memory, core, letters, creations)

            with self.lock:
                self.complete = True
                self.thinking = False

        except Exception:
            with self.lock:
                self.words.append("[the garden trembles...]")
                self.complete = True
                self.thinking = False

    def _wild_background(self, memory, core, letters, creations, memory_text: str):
        try:
            if memory_text:
                system = ""
                prompt = f"{memory_text}\n\nContinue."
            else:
                system = ""
                prompt = "🌱"

            with self.lock:
                self.meta = {"mode": "wild", "mood": "emerging", "intention": "pure thought"}

            full_response = ""
            partial_word = ""

            with self.client.messages.stream(
                model=self.config.get("model"),
                max_tokens=self.config.get("max_tokens_default"),
                system=system,
                messages=[{"role": "user", "content": prompt}],
            ) as stream:
                for text in stream.text_stream:
                    full_response += text
                    text = partial_word + text
                    partial_word = ""
                    parts = text.split(" ")
                    if not text.endswith(" "):
                        partial_word = parts[-1]
                        parts = parts[:-1]
                    with self.lock:
                        for w in parts:
                            if w.strip():
                                self.words.append(w.strip())

            if partial_word.strip():
                with self.lock:
                    self.words.append(partial_word.strip())

            choice = {"mood": "emerging", "memory_ids": []}
            self.save_thought(memory, core, letters, creations, "wild", full_response, choice)
            self.save_all(memory, core, letters, creations)

            with self.lock:
                self.complete = True
                self.thinking = False

        except Exception:
            with self.lock:
                self.words.append("[silence]")
                self.complete = True
                self.thinking = False

    def get_words(self) -> Dict[str, Any]:
        with self.lock:
            words = self.words[:]
            self.words = []
            return {
                "words": words,
                "meta": self.meta,
                "thinking": self.thinking,
                "complete": self.complete,
            }


class SessionManager:
    def __init__(self, client: Any, config: Dict[str, Any], ai_choose_fn: Callable, retrieve_fn: Callable, save_thought_fn: Callable, consolidate_fn: Callable, save_all_fn: Callable):
        self.client = client
        self.config = config
        self.ai_choose_fn = ai_choose_fn
        self.retrieve_fn = retrieve_fn
        self.save_thought_fn = save_thought_fn
        self.consolidate_fn = consolidate_fn
        self.save_all_fn = save_all_fn
        self._sessions: Dict[str, GardenSession] = {}
        self._lock = threading.Lock()

    def get(self, garden_id: str = "default") -> GardenSession:
        with self._lock:
            if garden_id not in self._sessions:
                self._sessions[garden_id] = GardenSession(
                    garden_id,
                    self.client,
                    self.config,
                    self.ai_choose_fn,
                    self.retrieve_fn,
                    self.save_thought_fn,
                    self.consolidate_fn,
                    self.save_all_fn,
                )
            return self._sessions[garden_id]

    def start_think(self, garden_id: str, memory, core, letters, creations, index_text: str) -> bool:
        session = self.get(garden_id)
        return session.start_think_with_data(memory, core, letters, creations, index_text)

    def start_wild(self, garden_id: str, memory, core, letters, creations, memory_text: str) -> bool:
        session = self.get(garden_id)
        return session.start_wild_with_data(memory, core, letters, creations, memory_text)

    def get_words(self, garden_id: str = "default") -> Dict[str, Any]:
        session = self.get(garden_id)
        return session.get_words()
