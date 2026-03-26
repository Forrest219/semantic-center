"""
BI Semantic Center - FastAPI 主入口
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import sys

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.mcp_server import (
    search_semantics,
    get_field_semantic,
    get_table_relationships,
    get_calculated_field,
    resolve_term,
    get_analysis_scenario,
    get_semantic_context,
    SemanticSearchRequest,
    SemanticSearchResponse
)
from api.nlp_to_sql import get_nl_to_sql, SQLResult
from api.query_router import get_router, QueryType, RoutedQuery
from api.glossary_search import get_glossary_search
from knowledge.rag_pipeline import get_rag_pipeline

app = FastAPI(
    title="BI Semantic Center API",
    description="企业级 BI 语义中心，支持语义搜索、NL to SQL、知识库问答",
    version="2.0.0"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# 语义搜索 API
# ============================================================

@app.post("/search", response_model=SemanticSearchResponse)
async def api_search_semantics(request: SemanticSearchRequest):
    """
    语义搜索接口

    根据查询文本搜索最相关的语义条目。
    """
    try:
        return search_semantics(request.query, request.top_k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/search", response_model=SemanticSearchResponse)
async def api_search_get(query: str, top_k: int = 5):
    """GET 方式的语义搜索"""
    return search_semantics(query, top_k)


# ============================================================
# 字段语义 API
# ============================================================

@app.get("/field/{table_id}/{field_name}")
async def api_get_field_semantic(table_id: str, field_name: str):
    """获取特定字段的语义信息"""
    result = get_field_semantic(table_id, field_name)
    if not result:
        raise HTTPException(status_code=404, detail="Field not found")
    return result


# ============================================================
# 表关系 API
# ============================================================

@app.get("/relationships", response_model=List[dict])
async def api_get_table_relationships():
    """获取所有表关系"""
    relationships = get_table_relationships()
    return [r.model_dump() for r in relationships]


# ============================================================
# 计算字段 API
# ============================================================

@app.get("/calculated/{field_name}")
async def api_get_calculated_field(field_name: str):
    """获取计算字段定义"""
    result = get_calculated_field(field_name)
    if not result:
        raise HTTPException(status_code=404, detail="Calculated field not found")
    return result.model_dump()


# ============================================================
# 术语解析 API
# ============================================================

@app.get("/term/{term}")
async def api_resolve_term(term: str):
    """解析业务术语为规范名称"""
    result = resolve_term(term)
    if not result:
        return {"term": term, "canonical": None, "found": False}
    return {"term": term, "canonical": result, "found": True}


# ============================================================
# 分析场景 API
# ============================================================

@app.get("/scenario/{scenario_name}")
async def api_get_analysis_scenario(scenario_name: str):
    """获取分析场景定义"""
    result = get_analysis_scenario(scenario_name)
    if not result:
        raise HTTPException(status_code=404, detail="Scenario not found")
    return result


# ============================================================
# 完整语义上下文 API
# ============================================================

@app.get("/context")
async def api_get_semantic_context():
    """获取完整语义上下文（用于 NL to SQL）"""
    return get_semantic_context()


# ============================================================
# NL to SQL API
# ============================================================

class NLtoSQLRequest(BaseModel):
    question: str
    target_dialect: str = "Generic SQL"


class NLtoSQLResponse(BaseModel):
    sql: str
    explanation: str
    tables_used: List[str]
    fields_used: List[str]
    metrics: List[str]
    dimensions: List[str]


@app.post("/nl-to-sql", response_model=NLtoSQLResponse)
async def api_nl_to_sql(request: NLtoSQLRequest):
    """
    自然语言转 SQL

    将用户的问题转换为 SQL 查询。
    """
    try:
        nl2sql = get_nl_to_sql()
        result = nl2sql.generate_sql(request.question, request.target_dialect)
        return NLtoSQLResponse(
            sql=result.sql,
            explanation=result.explanation,
            tables_used=result.tables_used,
            fields_used=result.fields_used,
            metrics=result.metrics,
            dimensions=result.dimensions
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# 查询路由 API
# ============================================================

class QueryRouteRequest(BaseModel):
    question: str


class QueryRouteResponse(BaseModel):
    query_type: str
    intent: str
    entities: list
    confidence: float
    recommended_action: str  # "data", "knowledge", "hybrid"


@app.post("/route")
async def api_route_query(request: QueryRouteRequest):
    """
    查询路由

    判断用户问题是"查数据"还是"问知识"，返回推荐的处理方式。
    """
    router = get_router()
    result = router.route(request.question)

    # 推荐处理方式
    action_map = {
        QueryType.DATA: "nl_to_sql",
        QueryType.KNOWLEDGE: "knowledge_base",
        QueryType.HYBRID: "hybrid",
        QueryType.UNKNOWN: "general"
    }

    return QueryRouteResponse(
        query_type=result.query_type.value,
        intent=result.intent,
        entities=result.entities,
        confidence=result.confidence,
        recommended_action=action_map.get(result.query_type, "general")
    )


# ============================================================
# 知识库问答 API
# ============================================================

class KnowledgeQARequest(BaseModel):
    question: str


class KnowledgeQAResponse(BaseModel):
    answer: str
    sources: List[str]
    confidence: float
    requires_verification: bool


@app.post("/knowledge/qa", response_model=KnowledgeQAResponse)
async def api_knowledge_qa(request: KnowledgeQARequest):
    """
    知识库问答

    回答业务术语、定义、区别等问题。
    """
    try:
        rag = get_rag_pipeline()
        result = rag.answer(request.question)
        return KnowledgeQAResponse(
            answer=result.answer,
            sources=result.sources,
            confidence=result.confidence,
            requires_verification=result.requires_verification
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/knowledge/term/{term_name}")
async def api_get_term(term_name: str):
    """
    获取术语定义

    返回指定术语的完整定义信息。
    """
    glossary = get_glossary_search()
    info = glossary.get_related_info(term_name)

    if not info.get("term"):
        raise HTTPException(status_code=404, detail="Term not found")

    return info


@app.get("/knowledge/compare/{term1}/{term2}")
async def api_compare_terms(term1: str, term2: str):
    """
    对比两个术语

    返回两个术语的区别。
    """
    glossary = get_glossary_search()
    comparison = glossary.compare_terms(term1, term2)

    if not comparison:
        raise HTTPException(status_code=404, detail="Terms not found or cannot compare")

    return comparison


@app.get("/knowledge/metrics")
async def api_list_metrics():
    """
    列出所有指标

    返回系统中所有已定义的指标。
    """
    glossary = get_glossary_search()
    return {"metrics": glossary.get_all_metrics()}


# ============================================================
# 智能问答 API（自动路由）
# ============================================================

class SmartQARequest(BaseModel):
    question: str


class SmartQAResponse(BaseModel):
    answer: str
    query_type: str
    sources: List[str]
    confidence: float
    sql: Optional[str] = None  # 如果是数据查询，返回生成的 SQL


@app.post("/ask", response_model=SmartQAResponse)
async def api_smart_qa(request: SmartQARequest):
    """
    智能问答

    自动判断问题类型，返回数据或知识回答。
    """
    router = get_router()
    route_result = router.route(request.question)

    if route_result.query_type == QueryType.KNOWLEDGE:
        # 知识查询
        rag = get_rag_pipeline()
        result = rag.answer(request.question)
        return SmartQAResponse(
            answer=result.answer,
            query_type="knowledge",
            sources=result.sources,
            confidence=result.confidence
        )

    elif route_result.query_type == QueryType.DATA:
        # 数据查询
        nl2sql = get_nl_to_sql()
        result = nl2sql.generate_sql(request.question)
        return SmartQAResponse(
            answer="请执行以下 SQL 查询数据",
            query_type="data",
            sources=result.tables_used,
            confidence=0.8,
            sql=result.sql
        )

    elif route_result.query_type == QueryType.HYBRID:
        # 混合查询（先知识后数据）
        rag = get_rag_pipeline()
        knowledge_result = rag.answer(request.question)
        nl2sql = get_nl_to_sql()
        data_result = nl2sql.generate_sql(request.question)

        answer = f"{knowledge_result.answer}\n\n---\n\n如需查看相关数据，可执行以下 SQL：\n```sql\n{data_result.sql}\n```"

        return SmartQAResponse(
            answer=answer,
            query_type="hybrid",
            sources=knowledge_result.sources + data_result.tables_used,
            confidence=min(knowledge_result.confidence, 0.8),
            sql=data_result.sql
        )

    else:
        # 无法判断
        return SmartQAResponse(
            answer="抱歉，我无法理解您的问题。请尝试重新描述。",
            query_type="unknown",
            sources=[],
            confidence=0.3
        )


# ============================================================
# 健康检查
# ============================================================

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "service": "semantic-center"}


@app.get("/")
async def root():
    """根路径"""
    return {
        "service": "BI Semantic Center API",
        "version": "2.0.0",
        "docs": "/docs",
        "endpoints": {
            # 语义搜索
            "search": "/search",
            "field": "/field/{table_id}/{field_name}",
            "relationships": "/relationships",
            "calculated": "/calculated/{field_name}",
            "term": "/term/{term}",
            "scenario": "/scenario/{scenario_name}",
            "context": "/context",
            # NL to SQL
            "nl_to_sql": "/nl-to-sql",
            # 知识库
            "route": "/route",
            "knowledge_qa": "/knowledge/qa",
            "knowledge_term": "/knowledge/term/{term_name}",
            "knowledge_compare": "/knowledge/compare/{term1}/{term2}",
            "knowledge_metrics": "/knowledge/metrics",
            # 智能问答
            "ask": "/ask"
        }
    }


# ============================================================
# 启动时初始化
# ============================================================

@app.on_event("startup")
async def startup_event():
    """启动时初始化语义中心"""
    print("=" * 50)
    print("BI Semantic Center API")
    print("=" * 50)
    # 触发语义中心初始化
    from api.semantic_center import get_semantic_center
    sc = get_semantic_center()
    print(f"Milvus connected, collection: {sc.COLLECTION_NAME}")
    print("Semantic indexing completed")
    print("=" * 50)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
