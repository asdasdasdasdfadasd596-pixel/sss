from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.db.models import Admin, Executor, Log, Service, Setting, Ticket, User
from app.domain.enums import UserRole


def _ensure_admin_record(session: AsyncSession, user: User) -> None:
    if user.role != UserRole.ADMIN:
        user.role = UserRole.ADMIN


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        result = await self.session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        username = username.strip().lstrip("@").lower()
        if not username:
            return None
        result = await self.session.execute(
            select(User).where(func.lower(User.username) == username)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def create(
        self,
        telegram_id: int,
        username: str | None,
        full_name: str | None,
        role: UserRole = UserRole.CLIENT,
    ) -> User:
        user = User(
            telegram_id=telegram_id,
            username=username,
            full_name=full_name,
            role=role,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def get_or_create(
        self,
        telegram_id: int,
        username: str | None,
        full_name: str | None,
    ) -> User:
        user = await self.get_by_telegram_id(telegram_id)
        if user:
            user.username = username
            user.full_name = full_name
            if settings.is_admin(telegram_id, username):
                _ensure_admin_record(self.session, user)
                result = await self.session.execute(select(Admin).where(Admin.user_id == user.id))
                if not result.scalar_one_or_none():
                    self.session.add(Admin(user_id=user.id))
            return user

        role = UserRole.ADMIN if settings.is_admin(telegram_id, username) else UserRole.CLIENT
        user = await self.create(telegram_id, username, full_name, role)
        if role == UserRole.ADMIN:
            self.session.add(Admin(user_id=user.id))
        return user

    async def update_phone(self, user: User, phone: str) -> User:
        user.phone = phone
        return user


class ExecutorRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> Executor | None:
        from app.db.models import User

        result = await self.session.execute(
            select(Executor)
            .join(User, Executor.user_id == User.id)
            .where(User.telegram_id == telegram_id)
            .options(selectinload(Executor.user))
        )
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: int) -> Executor | None:
        result = await self.session.execute(
            select(Executor).where(Executor.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, executor_id: int) -> Executor | None:
        return await self.session.get(Executor, executor_id, options=[selectinload(Executor.user)])

    async def get_active_all(self) -> list[Executor]:
        result = await self.session.execute(
            select(Executor)
            .where(Executor.is_active.is_(True))
            .options(selectinload(Executor.user))
            .order_by(Executor.display_name)
        )
        return list(result.scalars().all())

    async def get_all(self) -> list[Executor]:
        result = await self.session.execute(
            select(Executor).options(selectinload(Executor.user)).order_by(Executor.display_name)
        )
        return list(result.scalars().all())

    async def create(self, user_id: int, display_name: str) -> Executor:
        executor = Executor(user_id=user_id, display_name=display_name)
        self.session.add(executor)
        await self.session.flush()
        return executor

    async def delete(self, executor: Executor) -> None:
        await self.session.delete(executor)


class ServiceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_active_all(self) -> list[Service]:
        result = await self.session.execute(
            select(Service).where(Service.is_active.is_(True)).order_by(Service.sort_order, Service.id)
        )
        return list(result.scalars().all())

    async def get_all(self) -> list[Service]:
        result = await self.session.execute(
            select(Service).order_by(Service.sort_order, Service.id)
        )
        return list(result.scalars().all())

    async def get_by_id(self, service_id: int) -> Service | None:
        return await self.session.get(Service, service_id)

    async def create(self, name: str, sort_order: int = 0) -> Service:
        service = Service(name=name, sort_order=sort_order)
        self.session.add(service)
        await self.session.flush()
        return service

    async def delete(self, service: Service) -> None:
        service.is_active = False

    async def get_max_sort_order(self) -> int:
        result = await self.session.execute(select(Service.sort_order).order_by(Service.sort_order.desc()).limit(1))
        val = result.scalar_one_or_none()
        return val if val is not None else 0


class SettingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, key: str) -> Setting | None:
        result = await self.session.execute(select(Setting).where(Setting.key == key))
        return result.scalar_one_or_none()

    async def get_value(self, key: str, default: str = "") -> str:
        setting = await self.get(key)
        if setting and "text" in setting.value:
            return setting.value["text"]
        return default

    async def set_value(self, key: str, text: str) -> Setting:
        setting = await self.get(key)
        if setting:
            setting.value = {"text": text}
        else:
            setting = Setting(key=key, value={"text": text})
            self.session.add(setting)
        await self.session.flush()
        return setting

    async def get_all(self) -> list[Setting]:
        result = await self.session.execute(select(Setting).order_by(Setting.key))
        return list(result.scalars().all())


class LogRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        action: str,
        user_id: int | None = None,
        entity_type: str | None = None,
        entity_id: int | None = None,
        details: dict | None = None,
    ) -> Log:
        log = Log(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )
        self.session.add(log)
        await self.session.flush()
        return log
