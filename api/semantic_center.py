"""
BI Semantic Center - 语义索引和检索模块
"""
import os
import yaml
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from pydantic import BaseModel

# Milvus
from milvus import default_server
from pymilvus import connections, Collection, CollectionSchema, FieldSchema, DataType, utility

# Embedding
from sentence_transformers import SentenceTransformer

# 配置路径
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config", "schemas.yaml")


@dataclass
class SemanticItem:
    """语义条目"""
    id: str
    type: str  # data_source, table, field, metric, rule, term
    name: str
    description: str
    metadata: Dict[str, Any]
    vector: Optional[List[float]] = None


class SemanticSearchResult(BaseModel):
    """语义搜索结果"""
    id: str
    type: str
    name: str
    name_en: Optional[str] = None
    description: str
    score: float
    metadata: Dict[str, Any] = {}


class SemanticCenter:
    """语义中心核心类"""

    COLLECTION_NAME = "bi_semantics"

    def __init__(self):
        self.config = self._load_config()
        self.embedder = SentenceTransformer('all-MiniLM-L6-v2')
        self.collection = None
        self._connect_milvus()
        self._setup_collection()

    def _load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    def _connect_milvus(self):
        """连接 Milvus"""
        # 使用 Milvus Lite 模式（嵌入式）
        db_path = os.path.join(os.path.dirname(__file__), "..", "milvus-data")
        os.makedirs(db_path, exist_ok=True)

        # 启动嵌入式 Milvus
        default_server.start(data_path=db_path)

        # 连接
        connections.connect(
            alias="default",
            host="127.0.0.1",
            port=default_server.listen_port
        )
        print(f"Milvus connected on port {default_server.listen_port}")

    def _setup_collection(self):
        """设置 Collection"""
        # 删除已存在的 Collection
        if utility.has_collection(self.COLLECTION_NAME):
            utility.drop_collection(self.COLLECTION_NAME)

        # 定义 Schema
        fields = [
            FieldSchema(name="id", dtype=DataType.VARCHAR, max_length=256),
            FieldSchema(name="type", dtype=DataType.VARCHAR, max_length=64),
            FieldSchema(name="name", dtype=DataType.VARCHAR, max_length=256),
            FieldSchema(name="name_en", dtype=DataType.VARCHAR, max_length=256),
            FieldSchema(name="description", dtype=DataType.VARCHAR, max_length=4096),
            FieldSchema(name="metadata", dtype=DataType.VARCHAR, max_length=8192),  # JSON string
            FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=384),
        ]

        schema = CollectionSchema(fields=fields, description="BI Semantic Center")
        self.collection = Collection(name=self.COLLECTION_NAME, schema=schema)

        # 创建索引
        index_params = {
            "index_type": "IVF_FLAT",
            "metric_type": "L2",
            "params": {"nlist": 128}
        }
        self.collection.create_index(field_name="embedding", index_params=index_params)
        self.collection.load()

    def _text_to_vector(self, text: str) -> List[float]:
        """文本向量化"""
        return self.embedder.encode(text).tolist()

    def _build_semantic_text(self, item: Dict[str, Any], item_type: str) -> str:
        """构建语义搜索文本"""
        parts = []

        # 类型特定的处理
        if item_type == "field":
            parts.append(f"字段名称: {item.get('caption', item.get('name', ''))}")
            if item.get('description'):
                parts.append(f"描述: {item['description']}")
            if item.get('role'):
                parts.append(f"角色: {item['role']}")
            if item.get('aggregation'):
                parts.append(f"聚合方式: {item['aggregation']}")
            if item.get('business_terms'):
                parts.append(f"业务术语: {', '.join(item['business_terms'])}")

        elif item_type == "calculated_field":
            parts.append(f"计算字段: {item.get('name', '')}")
            if item.get('formula'):
                parts.append(f"公式: {item['formula']}")
            if item.get('description'):
                parts.append(f"描述: {item['description']}")
            if item.get('business_terms'):
                parts.append(f"业务术语: {', '.join(item['business_terms'])}")

        elif item_type == "table":
            parts.append(f"表名: {item.get('name', '')}")
            if item.get('name_en'):
                parts.append(f"英文名: {item['name_en']}")
            if item.get('description'):
                parts.append(f"描述: {item['description']}")
            if item.get('granularity'):
                parts.append(f"数据粒度: {item['granularity']}")

        elif item_type == "relationship":
            parts.append(f"关系: {item.get('source', '')} 到 {item.get('target', '')}")
            if item.get('description'):
                parts.append(f"描述: {item['description']}")
            if item.get('join_keys'):
                keys = [f"{k['source_key']} = {k['target_key']}" for k in item['join_keys']]
                parts.append(f"连接键: {', '.join(keys)}")

        elif item_type == "term":
            parts.append(f"术语: {item.get('term', '')}")
            parts.append(f"规范名称: {item.get('canonical_term', '')}")
            if item.get('synonyms'):
                parts.append(f"同义词: {', '.join(item['synonyms'])}")

        elif item_type == "business_rule":
            parts.append(f"规则: {item.get('description', '')}")
            if item.get('rule'):
                parts.append(f"规则内容: {item['rule']}")
            if item.get('warning'):
                parts.append(f"注意事项: {item['warning']}")

        elif item_type == "analysis_scenario":
            parts.append(f"分析场景: {item.get('name', '')}")
            if item.get('questions'):
                parts.append(f"常见问题: {'; '.join(item['questions'])}")
            if item.get('metrics'):
                parts.append(f"涉及指标: {', '.join(item['metrics'])}")
            if item.get('dimensions'):
                parts.append(f"涉及维度: {', '.join(item['dimensions'])}")

        return " | ".join(parts)

    def index_all(self):
        """索引所有语义数据"""
        import json
        entities = []

        # 索引数据源和字段
        for ds in self.config.get('semantic_schema', {}).get('data_sources', []):
            # 索引表
            table_text = self._build_semantic_text(ds, "table")
            table_vector = self._text_to_vector(table_text)

            entities.append([
                ds['id'],
                "table",
                ds.get('name', ''),
                ds.get('name_en', ''),
                ds.get('description', ''),
                json.dumps({"source": ds.get('source', ''), "granularity": ds.get('granularity', '')}),
                table_vector
            ])

            # 索引字段
            for field in ds.get('fields', []):
                field_text = self._build_semantic_text(field, "field")
                field_vector = self._text_to_vector(field_text)

                entities.append([
                    f"{ds['id']}.{field['name']}",
                    "field",
                    field.get('caption', field.get('name', '')),
                    field.get('name', ''),
                    field.get('description', ''),
                    json.dumps({
                        "table_id": ds['id'],
                        "table_name": ds.get('name', ''),
                        "role": field.get('role', ''),
                        "data_type": field.get('data_type', ''),
                        "aggregation": field.get('aggregation', ''),
                        "format": field.get('format', ''),
                        "business_terms": field.get('business_terms', [])
                    }),
                    field_vector
                ])

        # 索引计算字段
        for cf in self.config.get('semantic_schema', {}).get('calculated_fields', []):
            cf_text = self._build_semantic_text(cf, "calculated_field")
            cf_vector = self._text_to_vector(cf_text)

            entities.append([
                cf['id'],
                "calculated_field",
                cf.get('name', ''),
                cf.get('name_en', ''),
                cf.get('description', ''),
                json.dumps({
                    "formula": cf.get('formula', ''),
                    "format": cf.get('format', ''),
                    "business_terms": cf.get('business_terms', []),
                    "warnings": cf.get('warnings', [])
                }),
                cf_vector
            ])

        # 索引关系
        for rel in self.config.get('semantic_schema', {}).get('relationships', []):
            rel_text = self._build_semantic_text(rel, "relationship")
            rel_vector = self._text_to_vector(rel_text)

            entities.append([
                f"{rel['source']}_to_{rel['target']}",
                "relationship",
                f"{rel['source']} → {rel['target']}",
                "",
                rel.get('description', ''),
                json.dumps(rel),
                rel_vector
            ])

        # 索引术语
        for term in self.config.get('semantic_schema', {}).get('business_glossary', []):
            term_text = self._build_semantic_text(term, "term")
            term_vector = self._text_to_vector(term_text)

            entities.append([
                f"term_{term['term']}",
                "term",
                term.get('term', ''),
                term.get('canonical_term', ''),
                f"规范名称: {term.get('canonical_term', '')}",
                json.dumps({"synonyms": term.get('synonyms', [])}),
                term_vector
            ])

        # 索引规则
        for rule in self.config.get('semantic_schema', {}).get('business_rules', []):
            rule_text = self._build_semantic_text(rule, "business_rule")
            rule_vector = self._text_to_vector(rule_text)

            entities.append([
                rule['id'],
                "business_rule",
                rule.get('description', ''),
                "",
                rule.get('rule', ''),
                json.dumps({"warning": rule.get('warning', '')}),
                rule_vector
            ])

        # 索引分析场景
        for scenario in self.config.get('semantic_schema', {}).get('analysis_scenarios', []):
            scenario_text = self._build_semantic_text(scenario, "analysis_scenario")
            scenario_vector = self._text_to_vector(scenario_text)

            entities.append([
                scenario['id'],
                "analysis_scenario",
                scenario.get('name', ''),
                "",
                "",
                json.dumps({
                    "questions": scenario.get('questions', []),
                    "metrics": scenario.get('metrics', []),
                    "dimensions": scenario.get('dimensions', [])
                }),
                scenario_vector
            ])

        # 插入数据
        if entities:
            self.collection.insert(entities)
            self.collection.flush()
            print(f"Indexed {len(entities)} semantic items")

    def search(self, query: str, top_k: int = 5) -> List[SemanticSearchResult]:
        """语义搜索"""
        import json

        query_vector = self._text_to_vector(query)

        search_params = {"metric_type": "L2", "params": {"nlist": 128}}

        results = self.collection.search(
            data=[query_vector],
            anns_field="embedding",
            param=search_params,
            limit=top_k,
            output_fields=["id", "type", "name", "name_en", "description", "metadata"]
        )

        semantic_results = []
        for hits in results:
            for hit in hits:
                metadata = {}
                try:
                    metadata = json.loads(hit.entity.get('metadata', '{}'))
                except:
                    pass

                semantic_results.append(SemanticSearchResult(
                    id=hit.entity.get('id', ''),
                    type=hit.entity.get('type', ''),
                    name=hit.entity.get('name', ''),
                    name_en=hit.entity.get('name_en', ''),
                    description=hit.entity.get('description', ''),
                    score=hit.distance,
                    metadata=metadata
                ))

        return semantic_results

    def get_field_semantic(self, table_id: str, field_name: str) -> Optional[SemanticSearchResult]:
        """获取特定字段的语义"""
        field_id = f"{table_id}.{field_name}"
        results = self.search(field_id, top_k=1)
        return results[0] if results else None

    def get_table_relationships(self) -> List[Dict[str, Any]]:
        """获取所有表关系"""
        return self.config.get('semantic_schema', {}).get('relationships', [])

    def get_term_canonical_name(self, term: str) -> Optional[str]:
        """获取术语的规范名称"""
        glossary = self.config.get('semantic_schema', {}).get('business_glossary', [])
        for item in glossary:
            if term == item.get('term') or term in item.get('synonyms', []):
                return item.get('canonical_term')
        return None

    def get_calculated_field(self, field_name: str) -> Optional[Dict[str, Any]]:
        """获取计算字段定义"""
        calc_fields = self.config.get('semantic_schema', {}).get('calculated_fields', [])
        for cf in calc_fields:
            if field_name in [cf.get('name', ''), cf.get('name_en', '')] or \
               field_name in cf.get('business_terms', []):
                return cf
        return None

    def shutdown(self):
        """关闭连接"""
        connections.disconnect("default")
        default_server.stop()


# 全局实例
_semantic_center: Optional[SemanticCenter] = None


def get_semantic_center() -> SemanticCenter:
    """获取语义中心实例"""
    global _semantic_center
    if _semantic_center is None:
        _semantic_center = SemanticCenter()
        _semantic_center.index_all()
    return _semantic_center
