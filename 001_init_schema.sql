-- Migration 001: Initialize schema with pgvector support
-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Tenants (multi-tenant support)
CREATE TABLE IF NOT EXISTS tenants (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  plan TEXT DEFAULT 'starter',
  created_at TIMESTAMP DEFAULT now()
);

-- Users with Azure AD integration
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  azure_ad_object_id TEXT UNIQUE,
  email TEXT NOT NULL,
  role TEXT DEFAULT 'viewer', -- admin, legal, product, security, auditor, viewer
  created_at TIMESTAMP DEFAULT now(),
  UNIQUE(tenant_id, email)
);

-- Data sources (RSS/JSON feeds)
CREATE TABLE IF NOT EXISTS sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  url TEXT NOT NULL,
  country TEXT NOT NULL, -- US, EU, IN
  domain TEXT NOT NULL, -- ai, privacy, cyber
  format TEXT DEFAULT 'rss', -- rss, json, xml
  last_fetched TIMESTAMP,
  is_active BOOLEAN DEFAULT true,
  created_at TIMESTAMP DEFAULT now()
);

-- Raw documents (as fetched from sources)
CREATE TABLE IF NOT EXISTS raw_docs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  source_id UUID NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
  source_guid TEXT NOT NULL,
  fetched_at TIMESTAMP NOT NULL,
  raw_title TEXT,
  raw_body TEXT,
  raw_url TEXT,
  raw_meta JSONB DEFAULT '{}',
  content_hash TEXT NOT NULL,
  created_at TIMESTAMP DEFAULT now(),
  UNIQUE(tenant_id, source_id, source_guid)
);

-- Processed signals (normalized, classified, extracted)
CREATE TABLE IF NOT EXISTS signals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  raw_doc_id UUID NOT NULL REFERENCES raw_docs(id) ON DELETE CASCADE,
  normalized_title TEXT,
  normalized_summary TEXT,
  country TEXT,
  domain TEXT, -- ai, privacy, cyber, other
  published_at TIMESTAMP,
  severity SMALLINT DEFAULT 0, -- 0..10
  deadline DATE,
  llm_metadata JSONB DEFAULT '{}',
  created_at TIMESTAMP DEFAULT now()
);

-- Signal embeddings (pgvector)
CREATE TABLE IF NOT EXISTS signal_vectors (
  signal_id UUID PRIMARY KEY REFERENCES signals(id) ON DELETE CASCADE,
  embedding vector(1536),
  created_at TIMESTAMP DEFAULT now()
);

-- Company profiles
CREATE TABLE IF NOT EXISTS companies (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  countries TEXT[] DEFAULT '{}', -- ['US','EU','IN']
  products TEXT[] DEFAULT '{}', -- ['analytics','ai','payments']
  uses_ai BOOLEAN DEFAULT false,
  processes_personal_data BOOLEAN DEFAULT false,
  cross_border_transfers BOOLEAN DEFAULT false,
  profile_text TEXT,
  created_at TIMESTAMP DEFAULT now()
);

-- Company embeddings (for vector matching)
CREATE TABLE IF NOT EXISTS company_vectors (
  company_id UUID PRIMARY KEY REFERENCES companies(id) ON DELETE CASCADE,
  embedding vector(1536),
  created_at TIMESTAMP DEFAULT now()
);

-- Auto-generated tasks
CREATE TABLE IF NOT EXISTS tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  signal_id UUID NOT NULL REFERENCES signals(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT,
  suggested_actions JSONB DEFAULT '[]',
  assigned_to JSONB DEFAULT '{"teams":[],"users":[]}',
  due_date DATE,
  severity SMALLINT DEFAULT 0,
  status TEXT DEFAULT 'open', -- open, in_progress, done, archived
  created_by UUID REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMP DEFAULT now()
);

-- Signal history (audit trail)
CREATE TABLE IF NOT EXISTS signal_history (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  signal_id UUID NOT NULL REFERENCES signals(id) ON DELETE CASCADE,
  change_summary TEXT,
  changed_at TIMESTAMP DEFAULT now(),
  raw_snapshot JSONB
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_raw_docs_tenant_source ON raw_docs(tenant_id, source_id);
CREATE INDEX IF NOT EXISTS idx_signals_tenant_domain ON signals(tenant_id, domain);
CREATE INDEX IF NOT EXISTS idx_signals_tenant_country ON signals(tenant_id, country);
CREATE INDEX IF NOT EXISTS idx_signals_tenant_severity ON signals(tenant_id, severity);
CREATE INDEX IF NOT EXISTS idx_companies_tenant ON companies(tenant_id);
CREATE INDEX IF NOT EXISTS idx_tasks_tenant_status ON tasks(tenant_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_company_signal ON tasks(company_id, signal_id);

-- Vector index for similarity search
CREATE INDEX IF NOT EXISTS idx_signal_vectors_embedding ON signal_vectors USING ivfflat (embedding) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_company_vectors_embedding ON company_vectors USING ivfflat (embedding) WITH (lists = 100);

-- Row-Level Security (RLS) — enable multi-tenant isolation
ALTER TABLE raw_docs ENABLE ROW LEVEL SECURITY;
ALTER TABLE signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE signal_vectors ENABLE ROW LEVEL SECURITY;
ALTER TABLE companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE company_vectors ENABLE ROW LEVEL SECURITY;
ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE signal_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE sources ENABLE ROW LEVEL SECURITY;

-- RLS Policies (simplified for dev; in prod add app_tenant_id context)
CREATE POLICY raw_docs_tenant_policy ON raw_docs USING (tenant_id = current_setting('app.tenant_id')::uuid);
CREATE POLICY signals_tenant_policy ON signals USING (tenant_id = current_setting('app.tenant_id')::uuid);
CREATE POLICY companies_tenant_policy ON companies USING (tenant_id = current_setting('app.tenant_id')::uuid);
CREATE POLICY tasks_tenant_policy ON tasks USING (tenant_id = current_setting('app.tenant_id')::uuid);
