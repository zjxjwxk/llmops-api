#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
@Author :   Xinkang Wu
@Time   :   2026/2/21 18:18
@File   :   http.py
"""
import logging

from flask import Flask
from flask_cors import CORS
from flask_login import LoginManager
from flask_migrate import Migrate

from config import Config
from internal.exception import CustomException, UnauthorizedException
from internal.extension import logging_extension, redis_extension, celery_extension
from internal.extension.database_extension import ensure_database_exists, ensure_extensions
from internal.middleware import Middleware
from internal.router import Router
from pkg.response import json, Response, HttpCode
from pkg.sqlalchemy import SQLAlchemy


class Http(Flask):
    """HTTP服务引擎"""

    def __init__(
            self,
            *args,
            db: SQLAlchemy,
            migrate: Migrate,
            config: Config,
            login_manager: LoginManager,
            middleware: Middleware,
            router: Router,
            **kwargs
    ):
        # 1. 调用父类构造函数初始化
        super().__init__(*args, **kwargs)

        # 2. 初始化应用配置
        self.config.from_object(config)

        # 3. 注册异常处理器
        self.register_error_handler(Exception, self._error_handler)

        # 4. 初始化日志扩展（放到最前，确保后续初始化步骤的日志可输出）
        logging_extension.init_app(self)

        # 5. 检查数据库及必需扩展是否存在，若不存在则自动创建/安装
        ensure_database_exists(self.config["SQLALCHEMY_DATABASE_URI"])
        ensure_extensions(self.config["SQLALCHEMY_DATABASE_URI"])

        # 6. 初始化Flask扩展
        db.init_app(self)
        migrate.init_app(self, db, directory="internal/migration")
        redis_extension.init_app(self)
        celery_extension.init_app(self)
        login_manager.init_app(self)

        # 注册未授权处理器：@login_required鉴权失败时抛出业务异常，
        # 保证返回统一的JSON响应格式（code=unauthorized），而非HTML格式的HTTP 401
        @login_manager.unauthorized_handler
        def handle_unauthorized():
            raise UnauthorizedException("请登录后重试")

        # 7. 解决前后端跨域问题
        CORS(self, resources={
            r"/*": {
                "origins": [
                    "http://localhost:5173",
                    "http://127.0.0.1:5173",
                    "http://161.33.140.139:5173"
                ],
                "supports_credentials": True,
            }
        })

        # 8. 注册请求加载器
        login_manager.request_loader(middleware.request_loader)

        # 9. 注册应用路由
        router.register_router(self)

    def _error_handler(self, error: Exception):
        # 日志记录异常信息
        logging.error("An error occurred: %s", error, exc_info=True)

        # 自定义异常，返回对应异常信息作为响应
        if isinstance(error, CustomException):
            return json(Response(
                code=error.code,
                message=error.message,
                data=error.data if error.data is not None else {},
            ))

        # 非自定义异常
        if self.debug:
            # Debug模式下，直接返回异常
            raise error
        else:
            # 非Debug模式下，提取异常信息作为message，统一返回FAIL响应
            return json(Response(
                code=HttpCode.FAIL,
                message=str(error),
                data={},
            ))
