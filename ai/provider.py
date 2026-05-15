from abc import ABC, abstractmethod


class AIProvider(ABC):
    """Абстрактный интерфейс AI-провайдера."""

    @abstractmethod
    async def analyze_style(self, messages: list[str]) -> str:
        """
        Анализирует стиль пользователя по примерам его сообщений.
        Возвращает текстовое описание стиля.
        """
        ...

    @abstractmethod
    async def rewrite(self, text: str, examples: list[str]) -> str:
        """
        Переписывает текст в стиле пользователя.
        examples — примеры сообщений пользователя.
        """
        ...
