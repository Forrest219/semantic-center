"""
Semantic MCP Server - MCP 协议接口
"""
from typing import List, Optional
from pydantic import BaseModel

from .semantic_center import SemanticSearchResult, get_semantic_center


class SemanticSearchRequest(BaseModel):
    """语义搜索请求"""
    query: str
    top_k: int = 5


class SemanticSearchResponse(BaseModel):
    """语义搜索响应"""
    results: List[SemanticSearchResult]
    total: int


class TableRelationship(BaseModel):
    """表关系"""
    source: str
    target: str
    type: str
    description: str
    join_keys: List[dict]


class FieldSemantic(BaseModel):
    """字段语义"""
    id: str
    name: str
    name_en: str
    description: str
    role: str
    data_type: str
    aggregation: Optional[str]
    format: Optional[str]
    business_terms: List[str]


class CalculatedFieldDef(BaseModel):
    """计算字段定义"""
    name: str
    formula: str
    description: str
    format: str
    warnings: List[str]


def search_semantics(query: str, top_k: int = 5) -> SemanticSearchResponse:
    """
    MCP 工具: 搜索语义

    用法:
        search_semantics(query="利润分析", top_k=5)

    返回与查询最相关的语义条目，包括字段、表、术语、规则等。
    """
    sc = get_semantic_center()
    results = sc.search(query, top_k)
    return SemanticSearchResponse(results=results, total=len(results))


def get_field_semantic(table_id: str, field_name: str) -> Optional[FieldSemantic]:
    """
    MCP 工具: 获取字段语义

    用法:
        get_field_semantic(table_id="ds_orders", field_name="profit")

    返回指定字段的完整语义信息。
    """
    sc = get_semantic_center()
    result = sc.get_field_semantic(table_id, field_name)

    if result:
        return FieldSemantic(
            id=result.id,
            name=result.name,
            name_en=result.name_en or "",
            description=result.description,
            role=result.metadata.get('role', ''),
            data_type=result.metadata.get('data_type', ''),
            aggregation=result.metadata.get('aggregation'),
            format=result.metadata.get('format'),
            business_terms=result.metadata.get('business_terms', [])
        )
    return None


def get_table_relationships() -> List[TableRelationship]:
    """
    MCP 工具: 获取所有表关系

    用法:
        get_table_relationships()

    返回数据源之间的所有关联关系。
    """
    sc = get_semantic_center()
    relationships = sc.get_table_relationships()

    return [
        TableRelationship(
            source=rel['source'],
            target=rel['target'],
            type=rel['type'],
            description=rel.get('description', ''),
            join_keys=rel.get('join_keys', [])
        )
        for rel in relationships
    ]


def get_calculated_field(field_name: str) -> Optional[CalculatedFieldDef]:
    """
    MCP 工具: 获取计算字段定义

    用法:
        get_calculated_field(field_name="利润率")

    返回计算字段的公式和规则。
    """
    sc = get_semantic_center()
    cf = sc.get_calculated_field(field_name)

    if cf:
        return CalculatedFieldDef(
            name=cf.get('name', ''),
            formula=cf.get('formula', ''),
            description=cf.get('description', ''),
            format=cf.get('format', ''),
            warnings=cf.get('warnings', [])
        )
    return None


def resolve_term(term: str) -> Optional[str]:
    """
    MCP 工具: 解析业务术语

    用法:
        resolve_term(term="营收")

    将业务术语解析为规范名称。
    返回规范名称，如无法解析返回 None。
    """
    sc = get_semantic_center()
    return sc.get_term_canonical_name(term)


def get_analysis_scenario(scenario_name: str) -> Optional[dict]:
    """
    MCP 工具: 获取分析场景

    用法:
        get_analysis_scenario(scenario_name="利润分析")

    返回分析场景的完整定义，包括常见问题、指标、维度等。
    """
    sc = get_semantic_center()
    scenarios = sc.config.get('semantic_schema', {}).get('analysis_scenarios', [])

    for scenario in scenarios:
        if scenario_name in scenario.get('name', '') or scenario_name == scenario.get('id', ''):
            return scenario
    return None


def get_semantic_context() -> dict:
    """
    MCP 工具: 获取完整语义上下文

    用法:
        get_semantic_context()

    返回构建 NL to SQL prompt 所需的完整语义上下文。
    """
    sc = get_semantic_center()

    # 获取术语映射
    glossary = sc.config.get('semantic_schema', {}).get('business_glossary', [])
    term_definitions = []
    for term in glossary:
        term_definitions.append({
            "term": term.get('term', ''),
            "canonical": term.get('canonical_term', ''),
            "synonyms": term.get('synonyms', [])
        })

    # 获取计算字段
    calc_fields = sc.config.get('semantic_schema', {}).get('calculated_fields', [])
    calculated = []
    for cf in calc_fields:
        calculated.append({
            "name": cf.get('name', ''),
            "formula": cf.get('formula', ''),
            "description": cf.get('description', ''),
            "warnings": cf.get('warnings', [])
        })

    # 获取业务规则
    rules = sc.config.get('semantic_schema', {}).get('business_rules', [])
    business_rules = []
    for rule in rules:
        business_rules.append({
            "description": rule.get('description', ''),
            "rule": rule.get('rule', ''),
            "warning": rule.get('warning', '')
        })

    # 获取表结构
    data_sources = sc.config.get('semantic_schema', {}).get('data_sources', [])
    tables = []
    for ds in data_sources:
        fields = []
        for f in ds.get('fields', []):
            fields.append({
                "name": f.get('caption', f.get('name', '')),
                "name_en": f.get('name', ''),
                "role": f.get('role', ''),
                "type": f.get('data_type', ''),
                "description": f.get('description', '')
            })

        tables.append({
            "id": ds.get('id', ''),
            "name": ds.get('name', ''),
            "description": ds.get('description', ''),
            "fields": fields
        })

    return {
        "tables": tables,
        "relationships": sc.get_table_relationships(),
        "calculated_fields": calculated,
        "term_definitions": term_definitions,
        "business_rules": business_rules
    }


# MCP 工具清单
MCP_TOOLS = {
    "search_semantics": {
        "function": search_semantics,
        "description": "搜索语义条目",
        "parameters": {
            "query": "搜索查询文本",
            "top_k": "返回结果数量，默认5"
        }
    },
    "get_field_semantic": {
        "function": get_field_semantic,
        "description": "获取字段语义信息",
        "parameters": {
            "table_id": "表ID，如 ds_orders",
            "field_name": "字段名称"
        }
    },
    "get_table_relationships": {
        "function": get_table_relationships,
        "description": "获取所有表关系"
    },
    "get_calculated_field": {
        "function": get_calculated_field,
        "description": "获取计算字段定义",
        "parameters": {
            "field_name": "计算字段名称"
        }
    },
    "resolve_term": {
        "function": resolve_term,
        "description": "解析业务术语为规范名称",
        "parameters": {
            "term": "业务术语"
        }
    },
    "get_analysis_scenario": {
        "function": get_analysis_scenario,
        "description": "获取分析场景定义",
        "parameters": {
            "scenario_name": "场景名称"
        }
    },
    "get_semantic_context": {
        "function": get_semantic_context,
        "description": "获取完整语义上下文，用于构建 NL to SQL prompt"
    }
}
