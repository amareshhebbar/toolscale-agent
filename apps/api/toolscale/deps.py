from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from toolscale.config import Settings
from toolscale.db.memory import MemoryRepo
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
    guest_graph: Any = None
    guest_repo: MemoryRepo = field(default_factory=MemoryRepo)
    mock_app: Any = None

    @staticmethod
    def is_guest(user_id: str) -> bool:
        return str(user_id).startswith("guest:")

    def repo_for(self, user_id: str) -> Any:
        return self.guest_repo if self.is_guest(user_id) else self.repo

    def graph_for(self, user_id: str) -> Any:
        return self.guest_graph if self.is_guest(user_id) and self.guest_graph is not None else self.graph
