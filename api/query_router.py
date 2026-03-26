"""
Query Router - 查询路由
判断用户问题是"查数据"还是"问知识"，分发到对应处理模块
"""
from enum import Enum
from dataclasses import dataclass
from typing import Union, Optional
import re


class QueryType(Enum):
    """查询类型"""
    DATA = "data"           # 查数据（NL to SQL）
    KNOWLEDGE = "knowledge" # 问知识（知识库）
    HYBRID = "hybrid"      # 混合（两者都需要）
    UNKNOWN = "unknown"     # 无法判断


@dataclass
class RoutedQuery:
    """路由结果"""
    query_type: QueryType
    original_question: str
    intent: str
    entities: list  # 识别出的实体（指标名、时间等）
    confidence: float


class QueryRouter:
    """查询路由器"""

    # 知识查询关键词（问"是什么、为什么、区别、如何")
    KNOWLEDGE_PATTERNS = [
        r"是什么",
        r"什么是",
        r"为什么",
        r"怎么算",
        r"如何计算",
        r"有什么区别",
        r"区别是",
        r"定义",
        r"口径",
        r"原则",
        r"流程",
        r"策略",
        r"术语",
        r"概念",
        r"哪些",
        r"谁负责",
        r"谁制定的",
    ]

    # 指标名称（用于识别知识查询）
    METRIC_NAMES = [
        "日耗收入", "账单收入", "计收收入",
        "ARPU", "留存率", "转化率", "流失率",
        "毛利率", "净利率", "利润率",
        "GMV", "营收", "收入"
    ]

    # 数据查询关键词（问"多少、排名、占比、趋势"）
    DATA_PATTERNS = [
        r"多少",
        r"排名",
        r"占比",
        r"比例",
        r"趋势",
        r"增长",
        r"下降",
        r"最高",
        r"最低",
        r"最多",
        r"最少",
        r"有多少",
        r"第几",
        r"同比",
        r"环比",
        r"今年的",
        r"去年的",
        r"本月",
        r"上周",
        r"这个月",
    ]

    def __init__(self):
        self.knowledge_pattern = re.compile(
            "|".join(self.KNOWLEDGE_PATTERNS),
            re.IGNORECASE
        )
        self.data_pattern = re.compile(
            "|".join(self.DATA_PATTERNS),
            re.IGNORECASE
        )
        self.metric_pattern = re.compile(
            "|".join([re.escape(m) for m in self.METRIC_NAMES]),
            re.IGNORECASE
        )

    def route(self, question: str) -> RoutedQuery:
        """
        路由用户问题

        Args:
            question: 用户的问题

        Returns:
            RoutedQuery: 路由结果
        """
        question = question.strip()

        # 识别实体
        entities = self._extract_entities(question)

        # 判断类型
        is_knowledge = bool(self.knowledge_pattern.search(question))
        is_data = bool(self.data_pattern.search(question))
        has_metric = bool(self.metric_pattern.search(question))

        # 纯知识查询
        if is_knowledge and not is_data:
            return RoutedQuery(
                query_type=QueryType.KNOWLEDGE,
                original_question=question,
                intent=self._extract_intent(question),
                entities=entities,
                confidence=0.9
            )

        # 纯数据查询
        if is_data and not is_knowledge:
            return RoutedQuery(
                query_type=QueryType.DATA,
                original_question=question,
                intent=self._extract_intent(question),
                entities=entities,
                confidence=0.9
            )

        # 混合查询（如"为什么XX指标下降"）
        if is_knowledge and is_data:
            return RoutedQuery(
                query_type=QueryType.HYBRID,
                original_question=question,
                intent=self._extract_intent(question),
                entities=entities,
                confidence=0.8
            )

        # 纯指标名查询（如"日耗收入是什么"）
        if has_metric and len(question) < 20:
            return RoutedQuery(
                query_type=QueryType.KNOWLEDGE,
                original_question=question,
                intent=self._extract_intent(question),
                entities=entities,
                confidence=0.85
            )

        # 无法判断
        return RoutedQuery(
            query_type=QueryType.UNKNOWN,
            original_question=question,
            intent="unknown",
            entities=entities,
            confidence=0.3
        )

    def _extract_entities(self, question: str) -> list:
        """提取问题中的实体"""
        entities = []

        # 提取指标名
        metric_matches = self.metric_pattern.findall(question)
        entities.extend([{"type": "metric", "value": m} for m in metric_matches])

        # 提取时间
        time_patterns = [
            (r"202\d年", "year"),
            (r"202\d年\d+月", "month"),
            (r"本季", "quarter"),
            (r"本年|今年", "current_year"),
            (r"去年|上年", "last_year"),
            (r"上周|上个月|上月", "last_period"),
        ]
        for pattern, time_type in time_patterns:
            matches = re.findall(pattern, question)
            entities.extend([{"type": time_type, "value": m} for m in matches])

        return entities

    def _extract_intent(self, question: str) -> str:
        """提取意图"""
        if "什么" in question:
            if "区别" in question:
                return "compare"
            return "definition"
        if "为什么" in question:
            return "explain"
        if "多少" in question or "排名" in question:
            return "query"
        if "趋势" in question:
            return "trend"
        if "增长" in question or "下降" in question:
            return "change"
        return "general"


# 全局实例
_router: Optional[QueryRouter] = None


def get_router() -> QueryRouter:
    """获取路由器实例"""
    global _router
    if _router is None:
        _router = QueryRouter()
    return _router
