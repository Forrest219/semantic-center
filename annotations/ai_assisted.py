"""
AI 辅助语义标注模块
"""
import os
import anthropic
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class FieldAnnotation:
    """字段标注建议"""
    field_name: str
    suggested_caption: str
    suggested_description: str
    suggested_role: str  # dimension / measure
    suggested_data_type: str
    confidence: float
    reasoning: str


@dataclass
class TableAnnotation:
    """表标注建议"""
    table_name: str
    suggested_name: str
    suggested_description: str
    suggested_type: str  # fact_table / dimension_table
    confidence: float
    reasoning: str


@dataclass
class MetricAnnotation:
    """指标标注建议"""
    suggested_name: str
    suggested_formula: str
    suggested_description: str
    aggregation_type: str
    confidence: float
    reasoning: str


class AIAssistedAnnotator:
    """AI 辅助语义标注器"""

    def __init__(self, api_key: Optional[str] = None):
        self.client = anthropic.Anthropic(
            api_key=api_key or os.environ.get("ANTHROPIC_API_KEY")
        )

    def analyze_field(
        self,
        field_name: str,
        sample_values: List[Any],
        data_type: str,
        distribution: Optional[Dict[str, Any]] = None
    ) -> FieldAnnotation:
        """
        分析字段并建议语义标注

        Args:
            field_name: 原始字段名
            sample_values: 字段样本值
            data_type: 数据类型
            distribution: 分布统计（如唯一值数量、最大最小值等）
        """
        distribution_info = ""
        if distribution:
            distribution_info = f"""
【分布统计】
- 唯一值数量: {distribution.get('unique_count', 'N/A')}
- 空值比例: {distribution.get('null_ratio', 'N/A')}
- 最小值: {distribution.get('min', 'N/A')}
- 最大值: {distribution.get('max', 'N/A')}
- 平均值: {distribution.get('mean', 'N/A')}" if distribution else ""

        prompt = f"""你是一个 BI 数据分析师，擅长为数据字段命名和添加业务语义。

【待分析字段】
- 原始名称: {field_name}
- 数据类型: {data_type}
- 样本值: {sample_values[:10] if len(sample_values) > 10 else sample_values}
{distribution_info}

请分析这个字段并给出语义标注建议：
1. caption: 中文显示名称
2. description: 业务定义描述
3. role: 角色（dimension 或 measure）
4. confidence: 置信度（0-1）

请以 JSON 格式返回：
{{
  "suggested_caption": "...",
  "suggested_description": "...",
  "suggested_role": "dimension 或 measure",
  "confidence": 0.0-1.0,
  "reasoning": "..."
}}"""

        response = self.client.messages.create(
            model="claude-opus-4-6",
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}]
        )

        import json
        try:
            result = json.loads(response.content[0].text.strip())
            return FieldAnnotation(
                field_name=field_name,
                suggested_caption=result.get('suggested_caption', field_name),
                suggested_description=result.get('suggested_description', ''),
                suggested_role=result.get('suggested_role', 'dimension'),
                suggested_data_type=data_type,
                confidence=result.get('confidence', 0.5),
                reasoning=result.get('reasoning', '')
            )
        except:
            # 解析失败时返回默认值
            return FieldAnnotation(
                field_name=field_name,
                suggested_caption=field_name,
                suggested_description='',
                suggested_role='dimension' if data_type == 'string' else 'measure',
                suggested_data_type=data_type,
                confidence=0.3,
                reasoning='AI 解析失败，使用默认值'
            )

    def suggest_relationships(
        self,
        table1_name: str,
        table1_fields: List[str],
        table2_name: str,
        table2_fields: List[str]
    ) -> List[Dict[str, Any]]:
        """
        建议两个表之间的关联关系

        Args:
            table1_name: 表1名称
            table1_fields: 表1字段列表
            table2_name: 表2名称
            table2_fields: 表2字段列表

        Returns:
            可能的关联关系列表
        """
        prompt = f"""你是一个数据建模专家，擅长发现表之间的关联关系。

【表1】
- 名称: {table1_name}
- 字段: {table1_fields}

【表2】
- 名称: {table2_name}
- 字段: {table2_fields}

请分析这两个表之间可能的关联关系。只考虑字段名匹配或语义匹配的情况。

返回 JSON 数组格式：
[
  {{
    "source_key": "字段名",
    "target_key": "字段名",
    "relationship_type": "one_to_one 或 many_to_one",
    "confidence": 0.0-1.0,
    "reasoning": "..."
  }}
]

如果没有发现明显关联，返回空数组 []。"""

        response = self.client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        import json
        try:
            return json.loads(response.content[0].text.strip())
        except:
            return []

    def suggest_calculated_field(
        self,
        base_fields: List[Dict[str, str]],
        analysis_goal: str
    ) -> List[MetricAnnotation]:
        """
        基于现有字段和建议分析目标，计算字段

        Args:
            base_fields: 现有字段列表 [{"name": "...", "type": "measure/dimension"}]
            analysis_goal: 分析目标描述

        Returns:
            建议的计算字段列表
        """
        fields_md = "\n".join([
            f"- {f['name']} ({f['type']})" for f in base_fields
        ])

        prompt = f"""你是一个 BI 指标设计专家，擅长设计有业务意义的计算指标。

【现有字段】
{fields_md}

【分析目标】
{analysis_goal}

请基于现有字段，建议可能有价值的计算指标。只考虑在现有字段基础上通过计算得出的指标。

返回 JSON 数组格式：
[
  {{
    "suggested_name": "指标名称",
    "suggested_formula": "计算公式，如 SUM(x)/SUM(y)",
    "suggested_description": "业务定义",
    "aggregation_type": "SUM/AVG/COUNTD 等",
    "confidence": 0.0-1.0,
    "reasoning": "..."
  }}
]"""

        response = self.client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        import json
        try:
            results = json.loads(response.content[0].text.strip())
            return [
                MetricAnnotation(
                    suggested_name=r.get('suggested_name', ''),
                    suggested_formula=r.get('suggested_formula', ''),
                    suggested_description=r.get('suggested_description', ''),
                    aggregation_type=r.get('aggregation_type', 'SUM'),
                    confidence=r.get('confidence', 0.5),
                    reasoning=r.get('reasoning', '')
                )
                for r in results
            ]
        except:
            return []

    def batch_analyze_fields(
        self,
        fields: List[Dict[str, Any]]
    ) -> List[FieldAnnotation]:
        """
        批量分析字段

        Args:
            fields: 字段列表，每项包含 name, data_type, sample_values, distribution

        Returns:
            标注建议列表
        """
        results = []
        for field in fields:
            annotation = self.analyze_field(
                field_name=field.get('name', ''),
                sample_values=field.get('sample_values', []),
                data_type=field.get('data_type', 'string'),
                distribution=field.get('distribution')
            )
            results.append(annotation)
        return results


# 全局实例
_annotator: Optional[AIAssistedAnnotator] = None


def get_annotator() -> AIAssistedAnnotator:
    """获取标注器实例"""
    global _annotator
    if _annotator is None:
        _annotator = AIAssistedAnnotator()
    return _annotator
