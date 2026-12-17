#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
@Author :   Xinkang Wu
@Time   :   2026/2/24 23:47
@File   :   database_extension.py
"""
import logging

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from pkg.sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# 数据库引导日志logger：根日志级别默认为WARNING，会过滤掉INFO级别日志。
# 这里仅将本模块的logger级别显式设置为INFO，使数据库检查日志可输出，
# 而不改动全局日志级别（避免SQLAlchemy回显、httpx等三方库的INFO日志刷屏）。
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 模型依赖的PostgreSQL扩展列表：
# 模型与服务端默认值使用了uuid_generate_v4()等函数，依赖uuid-ossp扩展，
# 而新建的数据库默认不会启用任何扩展，因此需要额外检查安装
REQUIRED_EXTENSIONS = ("uuid-ossp",)


def ensure_database_exists(database_uri: str) -> None:
    """检查目标数据库是否存在，若不存在则自动创建

    PostgreSQL不支持CREATE DATABASE IF NOT EXISTS语法，
    因此先连接默认的postgres维护数据库检查目标数据库是否存在，
    不存在时再执行创建。
    """
    url = make_url(database_uri)
    database = url.database

    # 连接串未指定数据库名时，无需检查
    if not database:
        logger.warning("SQLALCHEMY_DATABASE_URI未指定数据库名，跳过数据库存在性检查")
        return

    # 连接默认的postgres维护数据库来检查并创建目标数据库
    admin_url = url.set(database="postgres")
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            # 检查目标数据库是否存在
            result = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :database"),
                {"database": database},
            ).fetchone()

            # 数据库不存在，则创建（CREATE DATABASE不能在事务中执行，需要AUTOCOMMIT隔离级别）
            if result is None:
                quoted_database = engine.dialect.identifier_preparer.quote_identifier(database)
                conn.execute(text(f"CREATE DATABASE {quoted_database}"))
                logger.info("数据库 '%s' 不存在，已自动创建", database)
            else:
                logger.info("数据库 '%s' 已存在，跳过创建", database)
    finally:
        engine.dispose()


def ensure_extensions(database_uri: str) -> None:
    """检查目标数据库中必需的PostgreSQL扩展是否存在，若不存在则自动安装

    需要在ensure_database_exists之后调用（要连接目标数据库本身）。
    """
    url = make_url(database_uri)

    # 连接串未指定数据库名时，无需检查
    if not url.database:
        return

    engine = create_engine(database_uri, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            for extension in REQUIRED_EXTENSIONS:
                # 检查扩展是否已安装
                result = conn.execute(
                    text("SELECT 1 FROM pg_extension WHERE extname = :extension"),
                    {"extension": extension},
                ).fetchone()

                # 扩展不存在，则安装
                if result is None:
                    quoted_extension = engine.dialect.identifier_preparer.quote_identifier(extension)
                    try:
                        conn.execute(text(f"CREATE EXTENSION {quoted_extension}"))
                        logger.info("扩展 '%s' 不存在，已自动安装", extension)
                    except Exception as e:
                        # 安装扩展需要超级用户权限，失败时仅记录警告，不阻塞应用启动
                        logger.warning(
                            "扩展 '%s' 不存在且自动安装失败：%s，"
                            "如需使用请以超级用户手动执行 CREATE EXTENSION \"%s\"",
                            extension, e, extension,
                        )
    finally:
        engine.dispose()