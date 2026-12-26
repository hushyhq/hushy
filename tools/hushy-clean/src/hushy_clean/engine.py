"""The model, loaded once. The fixed prompt is read once too, so that each call pays only for its own words."""

import copy
import sys
from concurrent.futures import ThreadPoolExecutor

from . import prompt
from .digits import with_right_digits
from .text import answer_in, is_believable, should_clean


def checked(transcript: str, text: str | None) -> str:
    """The model's text when it passes the checks, or else the words as they were."""
    if not text or not is_believable(transcript, text):
        return transcript
    return with_right_digits(transcript, text) or transcript


class Engine:
    """MLX wants one thread to own a model, and a server answers on many. So all model work happens on this one."""

    def __init__(self) -> None:
        self._thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="model")
        self._thread.submit(self._load).result()

    def _load(self) -> None:
        from mlx_lm import load
        from mlx_lm.models.cache import make_prompt_cache

        self.model, self.tokenizer = load(prompt.MODEL, revision=prompt.REVISION)
        one, two = self._tokens("a"), self._tokens("zebra")
        shared = next(i for i, (a, b) in enumerate(zip(one, two)) if a != b)
        self._head = one[:shared]
        self._cache = make_prompt_cache(self.model)
        self._read(self._head, self._cache)

    def _tokens(self, transcript: str) -> list[int]:
        return self.tokenizer.apply_chat_template(
            prompt.messages(transcript), add_generation_prompt=True, enable_thinking=False, return_dict=False)

    def _read(self, tokens: list[int], cache) -> None:
        import mlx.core as mx

        self.model(mx.array([tokens]), cache=cache)
        mx.eval([c.state for c in cache])

    def clean(self, transcript: str) -> str:
        """The message, or the transcript itself when anything is wrong. Never fewer words by accident."""
        if not should_clean(transcript):
            return transcript
        try:
            raw = self._thread.submit(self._write, transcript).result()
        except Exception as error:  # a rough message is better than none
            print(f"hushy-clean: {type(error).__name__}, so the words are unchanged", file=sys.stderr)
            return transcript
        return checked(transcript, answer_in(raw))

    def _write(self, transcript: str) -> str:
        from mlx_lm import generate
        from mlx_lm.sample_utils import make_sampler

        tokens = self._tokens(transcript)
        cache = None
        if tokens[: len(self._head)] == self._head:
            cache, tokens = copy.deepcopy(self._cache), tokens[len(self._head) :]
        limit = min(2048, 64 + 3 * len(transcript.split()) + len(transcript) // 3)
        return generate(self.model, self.tokenizer, prompt=tokens, max_tokens=limit, sampler=make_sampler(temp=0.0),
                        **({"prompt_cache": cache} if cache else {}))
