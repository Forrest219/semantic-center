"""
Glossary Search - 术语知识库搜索
"""
import os
import yaml
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class TermDefinition:
    """术语定义"""
    id: str
    name: str
    name_en: str
    definition: str
    formula: Optional[str]
    unit: Optional[str]
    applicable_scenarios: List[str]
    common_mistakes: List[Dict[str, str]]
    related_terms: List[str]
    examples: List[str]
    confidence: float = 1.0


@dataclass
class TermComparison:
    """术语对比"""
    term1: str
    term2: str
    comparison: str
    differences: List[str]


@dataclass
class FAQAnswer:
    """FAQ 回答"""
    question: str
    answer: str
    related_terms: List[str]


class GlossarySearch:
    """术语知识库搜索"""

    def __init__(self):
        self.glossary = self._load_glossary()

    def _load_glossary(self) -> Dict[str, Any]:
        """加载术语库"""
        config_path = os.path.join(
            os.path.dirname(__file__), "..", "config", "glossary.yaml"
        )
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    def search_term(self, query: str) -> Optional[TermDefinition]:
        """
        搜索术语定义

        Args:
            query: 搜索词（术语名、公式、场景等）

        Returns:
            TermDefinition 或 None
        """
        query_lower = query.lower()

        # 搜索收入类指标
        for metric in self.glossary.get('glossary', {}).get('revenue_metrics', []):
            if self._match_metric(metric, query_lower):
                return self._build_term_definition(metric)

        # 搜索其他指标
        for metric in self.glossary.get('glossary', {}).get('other_metrics', []):
            if self._match_metric(metric, query_lower):
                return self._build_term_definition(metric)

        return None

    def _match_metric(self, metric: Dict, query: str) -> bool:
        """判断是否匹配"""
        name = metric.get('name', '').lower()
        name_en = metric.get('name_en', '').lower()
        term_id = metric.get('id', '').lower()

        return (
            query in name or
            query in name_en or
            query in term_id or
            any(query in s.lower() for s in metric.get('applicable_scenarios', []))
        )

    def _build_term_definition(self, metric: Dict) -> TermDefinition:
        """构建术语定义对象"""
        return TermDefinition(
            id=metric.get('id', ''),
            name=metric.get('name', ''),
            name_en=metric.get('name_en', ''),
            definition=metric.get('definition', ''),
            formula=metric.get('formula'),
            unit=metric.get('unit'),
            applicable_scenarios=metric.get('applicable_scenarios', []),
            common_mistakes=metric.get('common_mistakes', []),
            related_terms=metric.get('related_terms', []),
            examples=metric.get('examples', [])
        )

    def compare_terms(self, term1: str, term2: str) -> Optional[TermComparison]:
        """
        对比两个术语

        Args:
            term1: 术语1
            term2: 术语2

        Returns:
            TermComparison 或 None
        """
        # 搜索两个术语
        t1 = self.search_term(term1)
        t2 = self.search_term(term2)

        if not t1 or not t2:
            return None

        # 构建对比
        differences = []
        if t1.formula and t2.formula and t1.formula != t2.formula:
            differences.append(f"计算公式不同：{t1.name}={t1.formula}，{t2.name}={t2.formula}")

        if t1.definition != t2.definition:
            differences.append(f"定义不同：{t1.definition} vs {t2.definition}")

        comparison = f"{t1.name} 和 {t2.name} 都是收入指标，但有以下区别："

        return TermComparison(
            term1=t1.name,
            term2=t2.name,
            comparison=comparison,
            differences=differences
        )

    def get_related_info(self, term_name: str) -> Dict[str, Any]:
        """
        获取术语的完整相关信息

        Args:
            term_name: 术语名称

        Returns:
            完整信息字典
        """
        # 术语定义
        term = self.search_term(term_name)

        # 关系图谱
        relationships = []
        for rel in self.glossary.get('glossary', {}).get('term_relationships', []):
            if term_name in rel.get('term', ''):
                relationships.append(rel)

        # 相关 FAQ
        faqs = []
        for faq in self.glossary.get('glossary', {}).get('faqs', []):
            if term_name in faq.get('question', ''):
                faqs.append(faq)

        # 业务规则
        rules = []
        for rule in self.glossary.get('glossary', {}).get('metric_rules', []):
            if term_name in rule.get('metric', ''):
                rules.append(rule)

        return {
            "term": term,
            "relationships": relationships,
            "faqs": faqs,
            "rules": rules
        }

    def find_faq(self, question: str) -> Optional[FAQAnswer]:
        """
        查找匹配的 FAQ

        Args:
            question: 用户问题

        Returns:
            FAQAnswer 或 None
        """
        question_lower = question.lower()

        # 精确匹配
        for faq in self.glossary.get('glossary', {}).get('faqs', []):
            faq_question = faq.get('question', '').lower()
            # 简单相似度匹配
            if self._similar(question_lower, faq_question):
                return FAQAnswer(
                    question=faq.get('question', ''),
                    answer=faq.get('answer', ''),
                    related_terms=faq.get('related_terms', [])
                )

        # 关键词匹配
        keywords = []
        for metric in self.glossary.get('glossary', {}).get('revenue_metrics', []):
            keywords.append(metric.get('name', ''))

        for keyword in keywords:
            if keyword in question:
                # 找到包含此关键词的 FAQ
                for faq in self.glossary.get('glossary', {}).get('faqs', []):
                    if keyword in faq.get('question', ''):
                        return FAQAnswer(
                            question=faq.get('question', ''),
                            answer=faq.get('answer', ''),
                            related_terms=faq.get('related_terms', [])
                        )

        return None

    def _similar(self, s1: str, s2: str, threshold: float = 0.6) -> bool:
        """简单相似度判断"""
        # 提取关键词
        words1 = set(s1.replace("?", "").replace("，", ",").split())
        words2 = set(s2.replace("?", "").replace("，", ",").split())

        if not words1 or not words2:
            return False

        intersection = len(words1 & words2)
        union = len(words1 | words2)

        return intersection / union >= threshold

    def get_all_metrics(self) -> List[str]:
        """获取所有指标名称"""
        metrics = []

        for metric in self.glossary.get('glossary', {}).get('revenue_metrics', []):
            metrics.append(metric.get('name', ''))

        for metric in self.glossary.get('glossary', {}).get('other_metrics', []):
            metrics.append(metric.get('name', ''))

        return metrics


# 全局实例
_glossary_search: Optional[GlossarySearch] = None


def get_glossary_search() -> GlossarySearch:
    """获取术语搜索实例"""
    global _glossary_search
    if _glossary_search is None:
        _glossary_search = GlossarySearch()
    return _glossary_search
