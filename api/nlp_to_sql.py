"""
NL to SQL 模块 - 自然语言转 SQL
"""
import os
import anthropic
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from api.mcp_server import get_semantic_context, get_table_relationships, get_calculated_field


@dataclass
class SQLResult:
    """SQL 生成结果"""
    sql: str
    explanation: str
    tables_used: List[str]
    fields_used: List[str]
    metrics: List[str]
    dimensions: List[str]


class NLtoSQL:
    """自然语言转 SQL 引擎"""

    def __init__(self, api_key: Optional[str] = None):
        self.client = anthropic.Anthropic(
            api_key=api_key or os.environ.get("ANTHROPIC_API_KEY")
        )

    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        context = get_semantic_context()

        # 格式化表结构
        tables_md = []
        for table in context['tables']:
            fields_md = []
            for f in table['fields']:
                field_desc = f"- **{f['name']}** ({f['name_en']}) - {f['type']} - {f['description']}"
                if f['role'] == 'measure':
                    field_desc += f" [度量]"
                else:
                    field_desc += f" [维度]"
                fields_md.append(field_desc)

            tables_md.append(f"### {table['name']}\n" + "\n".join(fields_md))

        # 格式化关系
        rels_md = []
        for rel in context['relationships']:
            keys = [f"{k['source_key']} = {k['target_key']}" for k in rel.get('join_keys', [])]
            rels_md.append(f"- **{rel['source']}** ↔ **{rel['target']}**: {', '.join(keys)}")

        # 格式化术语
        terms_md = []
        for term in context['term_definitions']:
            syns = ", ".join(term['synonyms']) if term['synonyms'] else "无"
            terms_md.append(f"- **{term['term']}** → {term['canonical']} (同义: {syns})")

        # 格式化计算字段
        calc_md = []
        for cf in context['calculated_fields']:
            warnings = "\n  - ".join(cf['warnings']) if cf['warnings'] else "无"
            calc_md.append(f"- **{cf['name']}**: {cf['formula']}\n  - {cf['description']}\n  - 注意: {warnings}")

        # 格式化规则
        rules_md = []
        for rule in context['business_rules']:
            rules_md.append(f"- **{rule['description']}**: {rule['rule']}")

        prompt = f"""你是一个专业的 BI 数据分析师，擅长将自然语言问题转换为准确的 SQL 查询。

【可用表结构】
{chr(10).join(tables_md)}

【表关系】
{chr(10).join(rels_md)}

【业务术语映射】
{chr(10).join(terms_md)}

【计算字段】
{chr(10).join(calc_md)}

【业务规则】
{chr(10).join(rules_md)}

【重要约束】
1. 利润率必须使用 SUM(profit)/SUM(sales)，禁止使用 AVG(profit/sales)
2. 订单数必须使用 COUNTD(order_id) 去重
3. 利润允许为负，不应过滤负值
4. 退货分析需要通过 order_id 关联退货表

请严格根据以上语义信息生成 SQL，不要臆造不存在的字段或表。"""

        return prompt

    def generate_sql(
        self,
        question: str,
        target_dialect: str = "Generic SQL"
    ) -> SQLResult:
        """
        将自然语言问题转换为 SQL

        Args:
            question: 用户的问题
            target_dialect: SQL 方言，默认通用 SQL

        Returns:
            SQLResult: 包含 SQL 和解释
        """
        context = get_semantic_context()

        # 检查是否涉及退货分析
        needs_return_join = any(
            keyword in question
            for keyword in ['退货', '退回去', 'return']
        )

        user_prompt = f"""用户问题：{question}

请生成 SQL 查询。{'注意：此问题涉及退货分析，需要关联 ds_returns 表。' if needs_return_join else ''}

请只返回 SQL，不要其他解释。"""

        response = self.client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            system=self._build_system_prompt(),
            messages=[
                {
                    "role": "user",
                    "content": user_prompt
                }
            ]
        )

        sql = response.content[0].text.strip()

        # 简单解析使用的字段和表
        tables_used = []
        fields_used = []
        metrics = []
        dimensions = []

        for table in context['tables']:
            if table['id'].lower() in sql.lower() or table['name'] in sql:
                tables_used.append(table['name'])
                for f in table['fields']:
                    if f['name_en'] in sql or f['name'] in sql:
                        fields_used.append(f['name'])
                        if f['role'] == 'measure':
                            metrics.append(f['name'])
                        else:
                            dimensions.append(f['name'])

        if needs_return_join and '退货明细表' not in tables_used:
            tables_used.append('退货明细表')

        return SQLResult(
            sql=sql,
            explanation="",
            tables_used=tables_used,
            fields_used=fields_used,
            metrics=metrics,
            dimensions=dimensions
        )


# 全局实例
_nl_to_sql: Optional[NLtoSQL] = None


def get_nl_to_sql() -> NLtoSQL:
    """获取 NL to SQL 实例"""
    global _nl_to_sql
    if _nl_to_sql is None:
        _nl_to_sql = NLtoSQL()
    return _nl_to_sql
