# BI Semantic Center

企业级 BI 语义中心，支持自然语言数据查询和知识库问答。

## 核心能力

- **语义搜索**: 基于向量数据库的语义检索
- **NL to SQL**: 自然语言转 SQL 查询
- **知识库问答**: 回答"XX指标是什么"等业务知识问题
- **智能路由**: 自动判断问题是查数据还是问知识
- **AI 辅助标注**: 自动发现并建议字段语义
- **MCP 集成**: 支持 MCP 协议

## 技术栈

| 组件 | 技术 |
|------|------|
| 向量数据库 | Milvus |
| NLP 引擎 | LangChain + Claude |
| API | FastAPI |
| 嵌入模型 | Sentence Transformers |

## 快速开始

### 1. 启动服务

```bash
cd ~/semantic-center
./start.sh
```

### 2. 配置环境变量

复制 `.env.example` 到 `.env`，填入您的 API Key：

```bash
cp .env.example .env
```

### 3. 访问 API

- API 文档: http://localhost:8000/docs
- 智能问答: http://localhost:8000/ask

## API 端点

### 语义搜索
| 端点 | 方法 | 说明 |
|------|------|------|
| `/search` | POST/GET | 语义搜索 |
| `/field/{table_id}/{field_name}` | GET | 获取字段语义 |
| `/relationships` | GET | 获取表关系 |
| `/calculated/{field_name}` | GET | 获取计算字段 |
| `/term/{term}` | GET | 术语解析 |
| `/context` | GET | 获取完整语义上下文 |

### NL to SQL
| 端点 | 方法 | 说明 |
|------|------|------|
| `/nl-to-sql` | POST | 自然语言转 SQL |
| `/route` | POST | 查询路由（判断类型） |

### 知识库问答
| 端点 | 方法 | 说明 |
|------|------|------|
| `/knowledge/qa` | POST | 知识库问答 |
| `/knowledge/term/{term_name}` | GET | 获取术语定义 |
| `/knowledge/compare/{term1}/{term2}` | GET | 对比两个术语 |
| `/knowledge/metrics` | GET | 列出所有指标 |

### 智能问答
| 端点 | 方法 | 说明 |
|------|------|------|
| `/ask` | POST | 智能问答（自动路由） |

## 使用示例

### 知识库问答

```bash
curl -X POST "http://localhost:8000/knowledge/qa" \
  -H "Content-Type: application/json" \
  -d '{"question": "日耗收入和账单收入有什么区别？"}'
```

### 智能问答（自动路由）

```bash
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"question": "日耗收入是什么？"}'
```

### 查询路由

```bash
curl -X POST "http://localhost:8000/route" \
  -H "Content-Type: application/json" \
  -d '{"question": "为什么销售额下降了？"}'
```

### NL to SQL

```bash
curl -X POST "http://localhost:8000/nl-to-sql" \
  -H "Content-Type: application/json" \
  -d '{"question": "2024年各区域的销售额是多少？"}'
```

## 项目结构

```
semantic-center/
├── docker-compose.yml       # Milvus 部署
├── requirements.txt          # Python 依赖
├── config/
│   ├── schemas.yaml          # 数据语义 Schema
│   └── glossary.yaml          # 术语知识库
├── api/
│   ├── main.py              # FastAPI 入口
│   ├── semantic_center.py    # 语义中心核心
│   ├── mcp_server.py         # MCP 工具
│   ├── query_router.py       # 查询路由
│   ├── glossary_search.py    # 术语搜索
│   └── nlp_to_sql.py         # NL to SQL
├── knowledge/
│   └── rag_pipeline.py       # RAG 问答
├── .env.example             # 环境变量模板
└── start.sh                  # 启动脚本
```

## 术语知识库

系统内置了常用指标术语的解释，包括：

### 收入类指标
| 指标 | 定义 |
|------|------|
| 日耗收入 | 客户实际消耗的服务量对应的收入，按天计算 |
| 账单收入 | 已出账的客户应付金额 |
| 计收收入 | 按权责发生制确认的收入 |

### 使用场景

```
用户问: "日耗收入是什么？" → 知识库直接回答
用户问: "哪个区域日耗收入最高？" → NL to SQL 生成查询
用户问: "为什么日耗收入下降了？" → 知识库 + 数据综合回答
```

## 下一步

1. **补充术语定义** - 编辑 `config/glossary.yaml` 填入你们特有的指标
2. **配置 API Key** - 复制 `.env.example` 为 `.env`
3. **启动 Milvus** - `docker-compose up -d milvus`
4. **测试智能问答** - `curl -X POST "http://localhost:8000/ask" -d '{"question":"XX指标是什么？"}'`

## License

MIT
