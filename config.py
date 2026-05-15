from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Telegram
    bot_token: str

    # OpenAI
    openai_api_key: str
    openai_model: str = "gpt-4o"

    # Database
    database_url: str

    # YooKassa
    yookassa_shop_id: str
    yookassa_secret_key: str

    # Subscription
    pro_price_rub: int = 299
    pro_description: str = "Write Like Me — Pro подписка (30 дней)"

    # Limits
    free_rewrites_per_day: int = 5
    free_max_chars: int = 1000  # лимит символов для бесплатных пользователей


settings = Settings()
