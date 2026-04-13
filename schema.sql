-- AI Resource Hub Database Schema
-- Expanded to cover all AI infrastructure

-- Main resources table
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    description TEXT,
    provider TEXT,
    website TEXT,
    github_url TEXT,
    documentation TEXT,
    
    -- Categorization
    category TEXT NOT NULL,  -- models, agents, compression, memory, etc.
    subcategory TEXT,         -- llm, vision, audio, embedding, etc.
    tags TEXT,               -- JSON array of tags
    
    -- Technical details
    capabilities TEXT,        -- JSON array
    supported_models TEXT,    -- JSON array (for frameworks)
    integrations TEXT,        -- JSON array (APIs, protocols)
    technical_notes TEXT,     -- Architecture, requirements, etc.
    
    -- Pricing
    pricing_model TEXT,      -- free, freemium, subscription, usage, enterprise
    pricing_notes TEXT,
    price_from REAL,
    price_to REAL,
    price_unit TEXT,         -- per month, per 1k tokens, per request
    
    -- Metadata
    source TEXT,             -- where discovered
    source_url TEXT,
    first_seen TEXT DEFAULT CURRENT_TIMESTAMP,
    last_updated TEXT,
    last_checked TEXT,
    
    -- Quality signals
    is_verified BOOLEAN DEFAULT 0,
    is_featured BOOLEAN DEFAULT 0,
    is_active BOOLEAN DEFAULT 1,
    confidence TEXT DEFAULT 'medium',  -- high, medium, low
    trust_score INTEGER,      -- 0-100 calculated score
    
    -- Stats
    github_stars INTEGER,
    github_forks INTEGER,
    github_issues INTEGER,
    downloads INTEGER,
    active_users INTEGER,
    uptime_percent REAL,
    
    metadata TEXT,           -- JSON for extra fields
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Resources have many-to-many with categories
CREATE TABLE IF NOT EXISTS resource_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    is_primary BOOLEAN DEFAULT 0,
    UNIQUE(resource_id, category)
);

-- Alternative names / aliases
CREATE TABLE IF NOT EXISTS resource_aliases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    alias TEXT NOT NULL,
    UNIQUE(resource_id, alias)
);

-- Benchmarks for models/agents
CREATE TABLE IF NOT EXISTS benchmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    benchmark_name TEXT NOT NULL,
    benchmark_full TEXT,      -- Full name (e.g., "Massive Multitask Language Understanding")
    score REAL,
    score_type TEXT,         -- accuracy, pass_at_1, tokens_per_sec, etc.
    rank INTEGER,
    rank_total INTEGER,      -- Total models in benchmark
    percentile REAL,        -- Calculated percentile
    source TEXT,             -- Official, third-party, self-reported
    source_url TEXT,
    evaluated_at TEXT,
    metadata TEXT,            -- JSON for extra data (params, context, etc.)
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(resource_id, benchmark_name, source)
);

-- Pricing history
CREATE TABLE IF NOT EXISTS pricing_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
    pricing_model TEXT,
    price_amount REAL,
    price_currency TEXT DEFAULT 'USD',
    price_unit TEXT,
    tier_name TEXT,
    features TEXT,           -- JSON array
    raw_pricing_page TEXT
);

-- Popularity metrics over time
CREATE TABLE IF NOT EXISTS metrics_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    metric_date TEXT NOT NULL,
    github_stars INTEGER,
    github_forks INTEGER,
    downloads INTEGER,
    active_users INTEGER,
    price_real REAL,         -- Snapshot of price at this date
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(resource_id, metric_date)
);

-- Use cases / what it's good for
CREATE TABLE IF NOT EXISTS use_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    use_case TEXT NOT NULL,
    description TEXT,
    rating INTEGER,          -- 1-5 how good this resource is for this use case
    UNIQUE(resource_id, use_case)
);

-- Comparisons (user-created or curated)
CREATE TABLE IF NOT EXISTS comparisons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    created_by TEXT,         -- 'admin', 'community', 'verified'
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    is_published BOOLEAN DEFAULT 0
);

CREATE TABLE IF NOT EXISTS comparison_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    comparison_id INTEGER REFERENCES comparisons(id) ON DELETE CASCADE,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    position INTEGER,
    notes TEXT               -- Why included, standout features
);

-- Reviews
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER REFERENCES resources(id) ON DELETE CASCADE,
    reviewer TEXT,           -- Anonymous or username
    rating INTEGER CHECK(rating >= 1 AND rating <= 5),
    title TEXT,
    content TEXT,
    pros TEXT,               -- JSON array
    cons TEXT,               -- JSON array
    use_case TEXT,           -- What they used it for
    is_verified BOOLEAN DEFAULT 0,  -- Verified purchase/user
    helpful_count INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Sources (discovery channels)
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT UNIQUE NOT NULL,
    source_type TEXT,        -- github, huggingface, arxiv, reddit, producthunt, manual, api
    base_url TEXT,
    api_endpoint TEXT,
    last_crawled TEXT,
    crawl_frequency TEXT,    -- daily, weekly, monthly
    is_active BOOLEAN DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Discovery runs (audit trail)
CREATE TABLE IF NOT EXISTS discovery_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER REFERENCES sources(id),
    started_at TEXT DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT,
    resources_found INTEGER DEFAULT 0,
    resources_new INTEGER DEFAULT 0,
    resources_updated INTEGER DEFAULT 0,
    resources_failed INTEGER DEFAULT 0,
    status TEXT DEFAULT 'running',
    error_message TEXT
);

-- Categories definitions
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    description TEXT,
    icon TEXT,               -- Emoji or icon name
    color TEXT,              -- Hex color for UI
    display_order INTEGER,
    is_active BOOLEAN DEFAULT 1
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_resources_name ON resources(name);
CREATE INDEX IF NOT EXISTS idx_resources_category ON resources(category);
CREATE INDEX IF NOT EXISTS idx_resources_provider ON resources(provider);
CREATE INDEX IF NOT EXISTS idx_resources_pricing ON resources(pricing_model);
CREATE INDEX IF NOT EXISTS idx_resources_confidence ON resources(confidence);
CREATE INDEX IF NOT EXISTS idx_benchmarks_resource ON benchmarks(resource_id);
CREATE INDEX IF NOT EXISTS idx_benchmarks_name ON benchmarks(benchmark_name);
CREATE INDEX IF NOT EXISTS idx_reviews_resource ON reviews(resource_id);
CREATE INDEX IF NOT EXISTS idx_metrics_resource_date ON metrics_history(resource_id, metric_date);
