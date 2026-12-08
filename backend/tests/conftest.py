import asyncio
from collections.abc import AsyncGenerator
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.core.rate_limit import rate_limiter
from app.database.base import Base
from app.database.session import get_db
from app.main import app as fastapi_app

DEFAULT_DB_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://easybiz:easybiz_dev_password@localhost:5432/easybiz",
)


def _derive_test_db_url(base_url: str) -> str:
    if os.getenv("TEST_DATABASE_URL"):
        return os.environ["TEST_DATABASE_URL"]
    prefix, _, db_name = base_url.rpartition("/")
    if not db_name.endswith("_test"):
        return f"{prefix}/{db_name}_test"
    return base_url


TEST_DATABASE_URL = _derive_test_db_url(DEFAULT_DB_URL)


async def _ensure_test_database() -> None:
    prefix, _, test_db_name = TEST_DATABASE_URL.rpartition("/")
    admin_url = f"{prefix}/postgres"
    admin_engine = create_async_engine(
        admin_url, isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    async with admin_engine.connect() as conn:
        exists = (
            await conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": test_db_name},
            )
        ).scalar_one_or_none()
        if not exists:
            await conn.execute(text(f'CREATE DATABASE "{test_db_name}"'))
    await admin_engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    await _ensure_test_database()
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with session_factory() as session:
        from app.models.agents import AgentDefinition

        for slug, name, desc, roles in (
            (
                "executive_agent",
                "Executive Agent",
                "Routes and synthesizes business requests.",
                ["owner", "manager", "cashier", "accountant"],
            ),
            (
                "inventory_agent",
                "Inventory Agent",
                "Analyzes stock balances and movements.",
                ["owner", "manager", "cashier"],
            ),
            (
                "finance_agent",
                "Finance Agent",
                "Analyzes P&L, receivables, and GST.",
                ["owner", "manager", "accountant"],
            ),
            (
                "sales_agent",
                "Sales Agent",
                "Analyzes sales trends and top products.",
                ["owner", "manager", "cashier", "accountant"],
            ),
            (
                "supplier_agent",
                "Supplier Agent",
                "Compares supplier pricing and prepares PO proposals.",
                ["owner", "manager"],
            ),
            (
                "customer_agent",
                "Customer Agent",
                "Identifies inactive customers and purchase profiles.",
                ["owner", "manager", "cashier", "accountant"],
            ),
            (
                "marketing_agent",
                "Marketing Agent",
                "Drafts retention campaigns for human approval.",
                ["owner", "manager"],
            ),
            (
                "bi_agent",
                "Business Intelligence Agent",
                "Compares period performance and analyzes profit drivers.",
                ["owner", "manager", "accountant"],
            ),
        ):
            session.add(
                AgentDefinition(
                    slug=slug,
                    name=name,
                    description=desc,
                    allowed_roles=roles,
                    is_active=True,
                )
            )
        await session.commit()
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[httpx.AsyncClient, None]:
    await rate_limiter.reset()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=fastapi_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    fastapi_app.dependency_overrides.clear()
    await rate_limiter.reset()
