# EvidenceOS

> **Turn documents into connected knowledge.**

EvidenceOS is an AI-powered research and knowledge intelligence platform that transforms unstructured documents into searchable, interconnected, and verifiable knowledge.

## Features

- **Document Intelligence**: Upload PDFs, DOCX, TXT, Markdown, and HTML with asynchronous extraction, chunking, and vector embedding (`pgvector`).
- **Source-Grounded AI Assistant (RAG)**: Conversational research assistant with hybrid search retrieval, reranking, and rigorous page-level source citations.
- **Connected Knowledge Graph**: Entity and relationship extraction visualized interactively using React Flow and NetworkX.
- **Hybrid Search Engine**: Combined full-text and semantic vector search with advanced filtering across workspaces and collections.
- **AI Evaluation Laboratory**: Dedicated experimental framework to evaluate retrieval precision, recall, answer relevance, and faithfulness.
- **Workspaces & Collaboration**: Multi-tenant data isolation with role-based access control (Owner, Admin, Editor, Viewer).

## Tech Stack

- **Frontend**: Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui, React Flow, Recharts.
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, Pydantic, Celery, Redis.
- **Database**: PostgreSQL with `pgvector`.
- **Infrastructure**: Docker Compose, Pytest, Vitest, Playwright.

## Local Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/Soham303/evidense_os.git
   cd evidense_os
   ```

2. Start infrastructure (PostgreSQL & Redis):
   ```bash
   docker compose up -d
   ```

3. Set up Backend (`apps/api`):
   ```bash
   cd apps/api
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

4. Set up Frontend (`apps/web`):
   ```bash
   cd ../web
   npm install
   npm run dev
   ```

## License

MIT License. See [LICENSE](LICENSE) for details.
