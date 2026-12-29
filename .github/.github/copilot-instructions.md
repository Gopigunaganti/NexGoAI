# NexGoAI — Engineering Instructions

## 1. Project Mission

Develop NexGoAI into a comprehensive, production-oriented Backend Engineering + Generative AI + Agentic AI platform.

This is an existing application. Improve it incrementally. Do not rewrite the entire application or remove existing features.

The developer is learning backend engineering, system design, distributed systems, and AI engineering. Explain architectural decisions and implementation details clearly.

## 2. Existing Technology Stack

### Backend
- Python
- FastAPI
- SQLAlchemy (async)
- PostgreSQL
- asyncpg
- Pydantic

### AI
- LangChain
- LangGraph
- Groq LLM
- FastEmbed
- pgvector
- RAG
- Agent workflows

### Frontend
- React
- Vite
- JavaScript

### Development
- macOS
- Local PostgreSQL
- Local development first
- Git and GitHub

Preserve existing dependencies unless there is a clear technical reason to change them.

## 3. Target Architecture

Use a modular monolith initially.

Target structure:

backend/
- main.py
- core/
  - config.py
  - logging.py
  - exceptions.py
  - security.py
- api/
  - v1/
    - router.py
    - endpoints/
- db/
  - base.py
  - session.py
- models/
- schemas/
- repositories/
- services/
- ai/
  - providers/
  - embeddings/
  - rag/
  - orchestration/
- workers/
- tests/

This is the target architecture, not a requirement to create every directory immediately.

Create modules only when the corresponding functionality is implemented.

## 4. Backend Engineering Requirements

Implement and progressively introduce:

- REST API design and API versioning
- Layered architecture
- Dependency injection
- Application factory and lifespan management
- Centralized configuration
- Structured logging
- Global exception handling
- Pydantic validation
- SQLAlchemy async sessions
- Database transactions
- Alembic migrations
- Database indexes and query optimization
- Repository and service patterns
- JWT authentication
- Refresh tokens
- OAuth2 and RBAC
- Redis caching
- Rate limiting
- Background processing
- Queue-based architecture
- Retry and timeout strategies
- Circuit breakers
- Idempotency
- Unit and integration testing
- Docker and CI/CD

## 5. AI Engineering Requirements

Develop the existing AI functionality into a reliable AI platform.

Implement progressively:

- LLM provider abstraction
- Prompt management and versioning
- Structured LLM outputs
- Function calling and tool execution
- Streaming responses
- Token usage tracking
- Model fallback and routing
- Embeddings
- Semantic search
- Advanced RAG
- Hybrid search
- Reranking
- Query rewriting
- Context compression
- Source citations
- RAG evaluation
- LangGraph stateful workflows
- Planning and task decomposition
- Multi-agent orchestration
- Supervisor and worker agents
- Agent memory
- Human approval workflows
- MCP integration
- Agent execution persistence
- AI observability and evaluation

## 6. Database and Infrastructure

Use PostgreSQL as the primary relational database and pgvector for vector search.

Introduce Redis when implementing caching, rate limiting, and distributed background processing.

Plan for the following entities as the system evolves:

- Users
- Roles
- Permissions
- Conversations
- Messages
- Documents
- Document chunks
- Agent sessions
- Agent plans
- Agent steps
- Tool executions
- Model usage
- Audit logs

Use object storage for document files when that capability is introduced.

Do not introduce unnecessary infrastructure prematurely.

## 7. Code Quality Rules

- Follow PEP 8.
- Use type hints.
- Prefer async operations for I/O.
- Use dependency injection.
- Keep functions focused and small.
- Avoid circular imports.
- Avoid global mutable application state.
- Never hardcode API keys, passwords, or credentials.
- Validate external inputs.
- Handle database transactions correctly.
- Use meaningful exception types.
- Add docstrings to important modules and public functions.
- Write tests for new business logic.
- Avoid duplicate implementations.
- Do not silently swallow exceptions.
- Do not introduce unnecessary abstractions.

## 8. Critical Existing-Feature Preservation

Preserve all currently working features:

- Normal AI chat
- Streaming chat
- Conversation history
- Conversation deletion
- PDF uploads
- PDF processing and chunking
- Embedding generation
- pgvector retrieval
- Source citations
- LangGraph Agent Mode

Do not change API request/response contracts unless explicitly required and documented.

Do not change embedding dimensions or the embedding model without a migration and re-indexing plan.

Do not remove existing database tables or data.

## 9. Learning and Explanation Requirements

For every implementation task, explain:

1. What problem are we solving?
2. Why does this problem matter in production?
3. What is the relevant backend or AI concept?
4. What architectural approach are we using?
5. Which files need modification?
6. What does each important code section do?
7. What alternatives exist?
8. What are the trade-offs?
9. How do we test the implementation?
10. What interview questions could be asked about this concept?

Do not just generate code. Teach the engineering concepts behind it.

## 10. Development Workflow

For every task:

1. Inspect the existing code before modifying it.
2. Identify dependencies and affected modules.
3. Explain the proposed changes.
4. Make the smallest safe implementation.
5. Add or update tests.
6. Run relevant tests and linting.
7. Report all modified files.
8. Explain any failed checks.
9. Provide commands to reproduce and verify the changes.

Do not claim tests passed unless they were actually executed.

Do not overwrite user changes or modify unrelated files.

Ask before performing destructive database operations, deleting files, or changing existing data.

## 11. Current Development Phase

We are currently in Phase 1: Backend Foundations.

Current task: Task 1 — Centralized Configuration.

Scope:
- Inspect existing environment configuration.
- Create backend/core/config.py.
- Centralize DATABASE_URL, GROQ_API_KEY, GROQ_MODEL, RAG_TOP_K, LOG_LEVEL, and CORS_ORIGINS.
- Validate required settings.
- Integrate settings with existing database, AI service, retrieval, and FastAPI modules.
- Preserve existing functionality.
- Avoid printing secrets in logs or terminal output.
- Test application startup and existing endpoints.

Do not implement authentication, Redis, microservices, or other future-phase features during this task.

## 12. Definition of Done

A task is complete only when:

- Implementation matches the agreed scope.
- Existing features remain functional.
- New functionality is tested.
- No secrets are exposed.
- No unnecessary dependencies or unrelated changes are introduced.
- The developer understands the implementation and its trade-offs.

Always prioritize correctness, maintainability, security, and learning over speed.
