from datetime import datetime, date, timedelta, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select, update

from config import settings
from database.models import Base, User, StyleProfile, Rewrite, Subscription

engine = create_async_engine(settings.database_url, echo=False)
async_session = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    """Создать таблицы при старте."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ─── User ────────────────────────────────────────────────────────────────────

async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    username: Optional[str] = None,
    first_name: Optional[str] = None,
) -> User:
    result = await session.execute(select(User).where(User.id == telegram_id))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(id=telegram_id, username=username, first_name=first_name)
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user


async def can_rewrite(session: AsyncSession, user: User) -> bool:
    """Проверяет, может ли пользователь сделать ещё один рерайт."""
    if user.is_pro:
        # Проверяем, не истекла ли подписка
        if user.pro_expires_at and user.pro_expires_at < datetime.now(timezone.utc):
            await session.execute(
                update(User).where(User.id == user.id).values(is_pro=False, pro_expires_at=None)
            )
            await session.commit()
            await session.refresh(user)
        else:
            return True

    today = date.today()
    if user.last_rewrite_date != today:
        # Новый день — сбрасываем счётчик
        await session.execute(
            update(User).where(User.id == user.id).values(
                daily_rewrites_count=0, last_rewrite_date=today
            )
        )
        await session.commit()
        await session.refresh(user)

    return user.daily_rewrites_count < settings.free_rewrites_per_day


async def increment_rewrite_count(session: AsyncSession, user_id: int):
    today = date.today()
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one()
    if user.last_rewrite_date != today:
        user.daily_rewrites_count = 1
        user.last_rewrite_date = today
    else:
        user.daily_rewrites_count += 1
    await session.commit()


async def activate_pro(session: AsyncSession, user_id: int):
    expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    await session.execute(
        update(User).where(User.id == user_id).values(is_pro=True, pro_expires_at=expires_at)
    )
    await session.commit()


# ─── Style Profile ────────────────────────────────────────────────────────────

async def save_style_profile(
    session: AsyncSession,
    user_id: int,
    messages: list[str],
    profile_text: str,
) -> StyleProfile:
    # Деактивируем старые профили
    await session.execute(
        update(StyleProfile)
        .where(StyleProfile.user_id == user_id, StyleProfile.is_active == True)
        .values(is_active=False)
    )
    profile = StyleProfile(user_id=user_id, messages=messages, profile_text=profile_text)
    session.add(profile)
    await session.commit()
    await session.refresh(profile)
    return profile


async def get_active_profile(session: AsyncSession, user_id: int) -> Optional[StyleProfile]:
    result = await session.execute(
        select(StyleProfile).where(
            StyleProfile.user_id == user_id,
            StyleProfile.is_active == True,
        )
    )
    return result.scalar_one_or_none()


# ─── Rewrite ──────────────────────────────────────────────────────────────────

async def save_rewrite(
    session: AsyncSession,
    user_id: int,
    original: str,
    rewritten: str,
) -> Rewrite:
    rewrite = Rewrite(user_id=user_id, original_text=original, rewritten_text=rewritten)
    session.add(rewrite)
    await session.commit()
    return rewrite


# ─── Subscription ─────────────────────────────────────────────────────────────

async def create_subscription(
    session: AsyncSession,
    user_id: int,
    payment_id: str,
    amount_rub: int,
) -> Subscription:
    sub = Subscription(user_id=user_id, payment_id=payment_id, amount_rub=amount_rub)
    session.add(sub)
    await session.commit()
    return sub


async def get_subscription_by_payment(
    session: AsyncSession,
    payment_id: str,
) -> Optional[Subscription]:
    result = await session.execute(
        select(Subscription).where(Subscription.payment_id == payment_id)
    )
    return result.scalar_one_or_none()


async def confirm_subscription(session: AsyncSession, payment_id: str):
    await session.execute(
        update(Subscription)
        .where(Subscription.payment_id == payment_id)
        .values(status="succeeded", paid_at=datetime.now(timezone.utc))
    )
    await session.commit()
