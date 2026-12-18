from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toolscale.config import Settings
from toolscale.db.repo import Repo
from toolscale.execution.executor import Executor
from toolscale.kb.store import KnowledgeBase
from toolscale.llm.client import BaseLLM
from toolscale.retrieval.cache import Cache
from toolscale.retrieval.index import ToolIndex


@dataclass
class Deps:
    settings: Settings
    llm: BaseLLM
    index: ToolIndex
    kb: KnowledgeBase
    executor: Executor
    repo: Repo
    cache: Cache
    graph: Any = None
