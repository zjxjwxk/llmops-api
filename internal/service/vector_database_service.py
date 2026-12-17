#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
向量数据库服务

@Author :   Xinkang Wu
@Time   :   2026/5/4 20:41
@File   :   vector_database_service.py
"""
import os
import threading

import weaviate
from injector import inject, singleton
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_weaviate import WeaviateVectorStore
from weaviate.client import WeaviateClient
from weaviate.collections import Collection
from weaviate.exceptions import UnexpectedStatusCodeError

from internal.service.embeddings_service import EmbeddingsService

# 向量数据库集合名称
COLLECTION_NAME = "Dataset"


@inject
@singleton
class VectorDatabaseService:
    """向量数据库服务"""

    embeddings_service: EmbeddingsService

    def __init__(self, embeddings_service: EmbeddingsService):
        self.embeddings_service = embeddings_service

        # 延迟连接Weaviate并创建向量数据库，避免应用启动时加载嵌入模型
        self._client: WeaviateClient | None = None
        self._vector_store: WeaviateVectorStore | None = None

        # 初始化锁：防止多线程同时进入延迟初始化（如IndexingService._completed的线程池），
        # WeaviateVectorStore构造时会"检查集合是否存在→不存在则创建"，并发下会重复创建集合，
        # 导致422 "class already exists"错误（文档解析失败）。
        # 必须用可重入锁RLock：vector_store的getter持锁期间会经_create_vector_store访问client
        # property，同一线程会再次进入锁，普通Lock会造成自死锁
        self._init_lock = threading.RLock()

    @property
    def client(self) -> WeaviateClient:
        if self._client is None:
            with self._init_lock:
                if self._client is None:
                    self._client = weaviate.connect_to_local(
                        host=os.getenv("WEAVIATE_HOST"),
                        port=int(os.getenv("WEAVIATE_PORT")),
                    )
        return self._client

    @property
    def vector_store(self) -> WeaviateVectorStore:
        if self._vector_store is None:
            with self._init_lock:
                if self._vector_store is None:
                    self._vector_store = self._create_vector_store()
        return self._vector_store

    def _create_vector_store(self) -> WeaviateVectorStore:
        """创建WeaviateVectorStore；多进程并发首次初始化时，若集合已被其他进程创建则捕获异常后重试"""

        try:
            return WeaviateVectorStore(
                client=self.client,
                index_name=COLLECTION_NAME,
                text_key="text",
                embedding=self.embeddings_service.cache_backed_embeddings
            )
        except UnexpectedStatusCodeError as e:
            # 多进程同时初始化时，其他进程可能已在"存在性检查"与"创建"之间抢先创建了集合，
            # 导致"class already exists"错误；此时集合已存在，重试构造（存在性检查通过，跳过创建）即可
            if "already exists" not in str(e):
                raise
            return WeaviateVectorStore(
                client=self.client,
                index_name=COLLECTION_NAME,
                text_key="text",
                embedding=self.embeddings_service.cache_backed_embeddings
            )

    def get_retriever(self) -> VectorStoreRetriever:
        """获取检索器"""
        return self.vector_store.as_retriever()

    @property
    def collection(self) -> Collection:
        return self.client.collections.get(COLLECTION_NAME)
