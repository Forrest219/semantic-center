"""
RAG Pipeline - 知识库问答
"""
import os
import anthropic
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from api.glossary_search import get_glossary_search, GlossarySearch


@dataclass
class RAGResult:
    """RAG 结果"""
    answer: str
    sources: List[str]
    confidence: float
    requires_verification: bool


class RAGPipeline:
    """知识库问答 Pipeline"""

    def __init__(self, api_key: Optional[str] = None):
        self.client = anthropic.Anthropic(
            api_key=api_key or os.environ.get("ANTHROPIC_API_KEY")
        )
        self.glossary = get_glossary_search()

    def answer(self, question: str) -> RAGResult:
        """
        回答用户问题

        Args:
            question: 用户问题

        Returns:
            RAGResult: 回答结果
        """
        # 1. 检查是否是术语定义问题
        term = self.glossary.search_term(question)
        if term:
            answer = self._build_term_answer(term)
            return RAGResult(
                answer=answer,
                sources=[f"术语库: {term.name}"],
                confidence=0.95,
                requires_verification=False
            )

        # 2. 检查是否是 FAQ
        faq = self.glossary.find_faq(question)
        if faq:
            return RAGResult(
                answer=faq.answer,
                sources=["FAQ 知识库"],
                confidence=0.9,
                requires_verification=False
            )

        # 3. 尝试术语对比
        comparison = self._try_compare(question)
        if comparison:
            return RAGResult(
                answer=comparison,
                sources=["术语对比"],
                confidence=0.85,
                requires_verification=False
            )

        # 4. 通用问答（使用 LLM + 术语上下文）
        answer = self._generic_answer(question)
        return RAGResult(
            answer=answer,
            sources=["LLM 生成"],
            confidence=0.7,
            requires_verification=True
        )

    def _build_term_answer(self, term) -> str:
        """构建术语定义回答"""
        parts = [f"**{term.name}** ({term.name_en})"]

        # 定义
        parts.append(f"\n\n**定义**：{term.definition}")

        # 公式
        if term.formula:
            parts.append(f"\n**计算公式**：{term.formula}")

        # 适用场景
        if term.applicable_scenarios:
            scenarios = "、".join(term.applicable_scenarios)
            parts.append(f"\n**适用场景**：{scenarios}")

        # 常见错误
        if term.common_mistakes:
            parts.append("\n\n**常见误区**：")
            for mistake in term.common_mistakes:
                parts.append(f"\n- **{mistake['mistake']}**：{mistake['explanation']}")

        # 相关术语
        if term.related_terms:
            related = "、".join(term.related_terms)
            parts.append(f"\n\n**相关术语**：{related}")

        # 示例
        if term.examples:
            parts.append("\n\n**示例**：")
            for ex in term.examples:
                parts.append(f"\n- {ex}")

        return "".join(parts)

    def _try_compare(self, question: str) -> Optional[str]:
        """尝试术语对比"""
        # 提取可能对比的术语
        all_metrics = self.glossary.get_all_metrics()
        found_terms = []

        for metric in all_metrics:
            if metric in question:
                found_terms.append(metric)

        if len(found_terms) >= 2:
            comparison = self.glossary.compare_terms(
                found_terms[0], found_terms[1]
            )
            if comparison:
                parts = [comparison.comparison, "\n\n"]
                for i, diff in enumerate(comparison.differences, 1):
                    parts.append(f"{i}. {diff}\n")

                # 添加相关术语信息
                t1 = self.glossary.search_term(found_terms[0])
                t2 = self.glossary.search_term(found_terms[1])

                if t1 and t2:
                    parts.append(f"\n\n**{t1.name}**：{t1.definition}\n")
                    parts.append(f"**{t2.name}**：{t2.definition}")

                return "".join(parts)

        return None

    def _generic_answer(self, question: str) -> str:
        """通用问答（使用 LLM）"""
        # 获取所有术语上下文
        all_metrics = self.glossary.get_all_metrics()

        context_parts = ["【可用术语定义】"]
        for metric in all_metrics:
            term = self.glossary.search_term(metric)
            if term:
                context_parts.append(f"\n{term.name}：{term.definition}")
                if term.formula:
                    context_parts.append(f"  公式：{term.formula}")

        context = "\n".join(context_parts)

        prompt = f"""你是一个业务数据助手，擅长回答业务术语相关的问题。

{context}

【用户问题】
{question}

请根据以上术语定义，用友好的方式回答用户问题。
如果问题中提到的术语不在上述列表中，请明确说明"暂无该术语的定义"。
"""

        response = self.client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        return response.content[0].text.strip()


# 全局实例
_rag_pipeline: Optional[RAGPipeline] = None


def get_rag_pipeline() -> RAGPipeline:
    """获取 RAG Pipeline 实例"""
    global _rag_pipeline
    if _rag_pipeline is None:
        _rag_pipeline = RAGPipeline()
    return _rag_pipeline
