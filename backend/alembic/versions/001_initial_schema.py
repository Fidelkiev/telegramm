"""initial schema: tenants, bots, chats, messages, documents, chunks, RLS

Revision ID: 001
Revises:
Create Date: 2026-12-13

"""
from alembic import op

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Tenants
    op.execute("""
        CREATE TABLE IF NOT EXISTS tenants (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            name VARCHAR(255) NOT NULL,
            email VARCHAR(255) NOT NULL UNIQUE,
            plan VARCHAR(50) NOT NULL DEFAULT 'starter',
            region VARCHAR(10) NOT NULL DEFAULT 'eu',
            status VARCHAR(20) NOT NULL DEFAULT 'active',
            encrypted_billing_data TEXT,
            daily_token_limit INTEGER NOT NULL DEFAULT 10000,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS bots (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            name VARCHAR(255) NOT NULL,
            encrypted_token TEXT NOT NULL,
            webhook_url VARCHAR(500),
            status VARCHAR(20) NOT NULL DEFAULT 'active',
            settings JSONB DEFAULT '{}',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS chats (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            bot_id UUID NOT NULL REFERENCES bots(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            telegram_chat_id BIGINT NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'active',
            user_data JSONB DEFAULT '{}',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE(bot_id, telegram_chat_id)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            chat_id UUID NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            role VARCHAR(20) NOT NULL,
            content TEXT NOT NULL,
            tokens_in INTEGER,
            tokens_out INTEGER,
            cost_usd FLOAT,
            model VARCHAR(50),
            intent_type VARCHAR(50),
            confidence FLOAT,
            metadata JSONB DEFAULT '{}',
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            filename VARCHAR(500) NOT NULL,
            file_size INTEGER NOT NULL DEFAULT 0,
            mime_type VARCHAR(100) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            chunk_count INTEGER NOT NULL DEFAULT 0,
            metadata JSONB DEFAULT '{}',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            content TEXT NOT NULL,
            embedding VECTOR(384),
            chunk_index INTEGER NOT NULL,
            token_count INTEGER NOT NULL DEFAULT 0,
            metadata JSONB DEFAULT '{}',
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            message_id UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE UNIQUE,
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            score INTEGER NOT NULL,
            comment TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            CONSTRAINT valid_score CHECK (score IN (-1, 1))
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS usage_events (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            bot_id UUID REFERENCES bots(id) ON DELETE SET NULL,
            event_type VARCHAR(50) NOT NULL,
            tokens_in INTEGER NOT NULL DEFAULT 0,
            tokens_out INTEGER NOT NULL DEFAULT 0,
            cost_usd FLOAT NOT NULL DEFAULT 0.0,
            model VARCHAR(50),
            latency_ms INTEGER,
            metadata JSONB DEFAULT '{}',
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS processed_updates (
            update_id BIGINT PRIMARY KEY,
            bot_id UUID NOT NULL REFERENCES bots(id) ON DELETE CASCADE,
            processed_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS operator_sessions (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            chat_id UUID NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            operator_id VARCHAR(100),
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            context JSONB DEFAULT '{}',
            started_at TIMESTAMPTZ DEFAULT NOW(),
            resolved_at TIMESTAMPTZ
        )
    """)

    # Indexes
    op.execute("CREATE INDEX IF NOT EXISTS idx_bots_tenant_id ON bots(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_bots_status ON bots(status)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_chats_bot_id ON chats(bot_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_chats_tenant_id ON chats(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_chats_telegram_chat_id ON chats(telegram_chat_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_chats_status ON chats(status)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_messages_chat_id ON messages(chat_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_messages_tenant_id ON messages(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_documents_tenant_id ON documents(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_chunks_tenant_id ON chunks(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_feedback_tenant_id ON feedback(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_feedback_score ON feedback(score)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_usage_events_tenant_id ON usage_events(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_usage_events_created_at ON usage_events(created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_processed_updates_bot_id ON processed_updates(bot_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_processed_updates_processed_at ON processed_updates(processed_at)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_operator_sessions_chat_id ON operator_sessions(chat_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_operator_sessions_tenant_id ON operator_sessions(tenant_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_operator_sessions_status ON operator_sessions(status)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)")

    # App role
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
                CREATE ROLE app_user;
            END IF;
        END
        $$
    """)

    # Row Level Security
    for table in (
        "bots", "chats", "messages", "documents", "chunks",
        "feedback", "usage_events", "operator_sessions",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation_{table} ON {table}
                USING (tenant_id = current_setting('app.current_tenant')::UUID)
        """)
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")

    # Grants
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user")
    op.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app_user")


def downgrade() -> None:
    op.execute("""
        DROP TABLE IF EXISTS operator_sessions, processed_updates, usage_events,
            feedback, chunks, documents, messages, chats, bots, tenants CASCADE
    """)
    op.execute("DROP ROLE IF EXISTS app_user")
    op.execute("DROP EXTENSION IF EXISTS vector")
    op.execute('DROP EXTENSION IF EXISTS "uuid-ossp"')
