from pathlib import Path

from openai import AsyncOpenAI

from config import settings
from ai.provider import AIProvider

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


def _load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


class OpenAIProvider(AIProvider):
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    async def analyze_style(self, messages: list[str]) -> str:
        template = _load_prompt("analyze_style.txt")
        messages_text = "\n---\n".join(messages)
        prompt = template.format(messages=messages_text)

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=600,
        )
        return response.choices[0].message.content.strip()

    async def rewrite(self, text: str, examples: list[str]) -> str:
        template = _load_prompt("rewrite.txt")
        # Берём до 10 примеров чтобы не переполнять контекст
        examples_text = "\n---\n".join(examples[:10])
        prompt = template.format(examples=examples_text, text=text)

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=2000,
        )
        return response.choices[0].message.content.strip()
