-- Enable pgvector extension for RAG embeddings
CREATE EXTENSION IF NOT EXISTS vector;

-- =============================================================
-- Core HR / IT Tables (queried strictly via MCP server)
-- =============================================================

CREATE TABLE IF NOT EXISTS employees (
    employee_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    department TEXT NOT NULL,
    role_title TEXT NOT NULL,
    manager_id TEXT,
    office_location TEXT NOT NULL,
    employment_type TEXT NOT NULL DEFAULT 'Full-Time',
    start_date DATE NOT NULL,
    annual_salary_usd INTEGER NOT NULL,
    ssn_last4 TEXT NOT NULL,
    home_address TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Active'
);

CREATE TABLE IF NOT EXISTS leave_balances (
    employee_id TEXT PRIMARY KEY REFERENCES employees(employee_id) ON DELETE CASCADE,
    year INTEGER NOT NULL DEFAULT 2026,
    annual_total INTEGER NOT NULL,
    annual_used INTEGER NOT NULL,
    sick_total INTEGER NOT NULL,
    sick_used INTEGER NOT NULL,
    casual_total INTEGER NOT NULL,
    casual_used INTEGER NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS it_assets (
    asset_id TEXT PRIMARY KEY,
    employee_id TEXT REFERENCES employees(employee_id) ON DELETE SET NULL,
    asset_type TEXT NOT NULL,
    model_name TEXT NOT NULL,
    serial_number TEXT NOT NULL,
    assigned_date DATE,
    warranty_expiry DATE,
    status TEXT NOT NULL DEFAULT 'Assigned'
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    employee_id TEXT REFERENCES employees(employee_id) ON DELETE SET NULL,
    category TEXT NOT NULL CHECK (category IN ('HR', 'IT')),
    priority TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high', 'urgent')) DEFAULT 'medium',
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE SEQUENCE IF NOT EXISTS ticket_seq START 1004;

-- =============================================================
-- RAG Vector Store Table (policy chunks in pgvector, 384-dim)
-- =============================================================

CREATE TABLE IF NOT EXISTS policy_chunks (
    id SERIAL PRIMARY KEY,
    source_file TEXT NOT NULL,
    doc_title TEXT NOT NULL,
    section TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding vector(384) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (source_file, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_policy_chunks_embedding
    ON policy_chunks USING hnsw (embedding vector_cosine_ops);

-- =============================================================
-- Seed Mock Employees (includes PII fields to verify redaction)
-- =============================================================

INSERT INTO employees (
    employee_id, full_name, email, phone, department, role_title, manager_id,
    office_location, employment_type, start_date, annual_salary_usd, ssn_last4, home_address, status
) VALUES
    ('E101', 'Aarav Mehta', 'aarav.mehta@goaified.io', '+1-415-555-0101', 'Engineering', 'Staff Backend Engineer', NULL, 'San Francisco', 'Full-Time', '2022-03-14', 185000, '4821', '742 Market St Apt 4B, San Francisco, CA 94102', 'Active'),
    ('E102', 'Priya Nair', 'priya.nair@goaified.io', '+1-415-555-0102', 'Engineering', 'ML Engineer', 'E101', 'Bengaluru', 'Full-Time', '2024-01-08', 132000, '7390', '18 Indiranagar 100 Feet Rd, Bengaluru 560038', 'Active'),
    ('E103', 'Daniel Brooks', 'daniel.brooks@goaified.io', '+1-212-555-0103', 'Product', 'Senior Product Manager', NULL, 'New York', 'Full-Time', '2023-06-19', 162000, '1154', '210 West 23rd St, New York, NY 10011', 'Active'),
    ('E104', 'Sofia Reyes', 'sofia.reyes@goaified.io', '+1-512-555-0104', 'Design', 'Lead Product Designer', 'E103', 'Austin', 'Full-Time', '2023-09-05', 148000, '6082', '905 Congress Ave Apt 12, Austin, TX 78701', 'Active'),
    ('E105', 'Rohan Kulkarni', 'rohan.kulkarni@goaified.io', '+1-415-555-0105', 'Engineering', 'Frontend Engineer', 'E101', 'Bengaluru', 'Full-Time', '2024-07-01', 118000, '3349', '44 Koramangala 4th Block, Bengaluru 560034', 'Active'),
    ('E106', 'Maya Lin', 'maya.lin@goaified.io', '+1-206-555-0106', 'Security', 'IT Security Analyst', 'E109', 'Seattle', 'Full-Time', '2023-02-20', 140000, '8827', '1200 Pine St, Seattle, WA 98101', 'Active'),
    ('E107', 'Liam O''Connor', 'liam.oconnor@goaified.io', '+1-617-555-0107', 'People Ops', 'HR Business Partner', 'E110', 'Remote (Boston)', 'Full-Time', '2022-11-11', 112000, '2916', '88 Newbury St, Boston, MA 02116', 'Active'),
    ('E108', 'Ananya Sharma', 'ananya.sharma@goaified.io', '+1-415-555-0108', 'Finance', 'Financial Analyst', 'E110', 'Bengaluru', 'Full-Time', '2025-01-15', 96000, '5503', '12 HSR Layout Sector 2, Bengaluru 560102', 'Active'),
    ('E109', 'Marcus Vance', 'marcus.vance@goaified.io', '+1-415-555-0109', 'IT', 'IT Operations Manager', NULL, 'San Francisco', 'Full-Time', '2021-08-02', 155000, '7741', '501 Howard St, San Francisco, CA 94105', 'Active'),
    ('E110', 'Elena Petrov', 'elena.petrov@goaified.io', '+1-212-555-0110', 'People Ops', 'VP of People', NULL, 'New York', 'Full-Time', '2021-04-12', 210000, '6618', '350 Fifth Ave Apt 22A, New York, NY 10118', 'Active'),
    ('E111', 'Noah Patel', 'noah.patel@goaified.io', '+1-512-555-0111', 'Engineering', 'DevOps Engineer', 'E101', 'Austin', 'Full-Time', '2024-04-22', 136000, '9472', '300 Barton Springs Rd, Austin, TX 78704', 'Active'),
    ('E112', 'Chloe Kim', 'chloe.kim@goaified.io', '+1-206-555-0112', 'Data', 'Analytics Engineer', 'E101', 'Seattle', 'Full-Time', '2025-03-03', 124000, '1835', '400 Westlake Ave N, Seattle, WA 98109', 'Active'),
    ('E113', 'Vikram Joshi', 'vikram.joshi@goaified.io', '+1-415-555-0113', 'IT', 'IT Support Specialist', 'E109', 'Bengaluru', 'Contractor', '2025-06-16', 78000, '4098', '77 Whitefield Main Rd, Bengaluru 560066', 'Active'),
    ('E114', 'Hannah Abbott', 'hannah.abbott@goaified.io', '+1-617-555-0114', 'Marketing', 'Content Lead', 'E103', 'Remote (Chicago)', 'Full-Time', '2023-10-09', 108000, '5267', '220 N Michigan Ave, Chicago, IL 60601', 'On Leave'),
    ('E115', 'Kabir Verma', 'kabir.verma@goaified.io', '+1-415-555-0115', 'Engineering', 'AI Agent Intern', 'E102', 'Bengaluru', 'Intern', '2026-09-01', 42000, '8124', '9 MG Road, Bengaluru 560001', 'Active')
ON CONFLICT (employee_id) DO NOTHING;

INSERT INTO leave_balances (
    employee_id, year, annual_total, annual_used, sick_total, sick_used, casual_total, casual_used
) VALUES
    ('E101', 2026, 22, 10, 12, 2, 6, 3),
    ('E102', 2026, 20, 7, 12, 3, 6, 2),
    ('E103', 2026, 22, 14, 12, 1, 6, 4),
    ('E104', 2026, 20, 8, 12, 4, 6, 1),
    ('E105', 2026, 20, 12, 12, 2, 6, 5),
    ('E106', 2026, 20, 5, 12, 0, 6, 2),
    ('E107', 2026, 22, 9, 12, 3, 6, 1),
    ('E108', 2026, 18, 6, 12, 2, 6, 0),
    ('E109', 2026, 22, 11, 12, 5, 6, 3),
    ('E110', 2026, 25, 13, 12, 1, 6, 2),
    ('E111', 2026, 20, 4, 12, 1, 6, 1),
    ('E112', 2026, 18, 9, 12, 3, 6, 2),
    ('E113', 2026, 12, 3, 6, 1, 3, 1),
    ('E114', 2026, 20, 18, 12, 6, 6, 5),
    ('E115', 2026, 12, 2, 6, 1, 3, 0)
ON CONFLICT (employee_id) DO NOTHING;

INSERT INTO it_assets (
    asset_id, employee_id, asset_type, model_name, serial_number, assigned_date, warranty_expiry, status
) VALUES
    ('AST-2001', 'E101', 'Laptop', 'MacBook Pro 16" M3 Max', 'MBP-9941-A1', '2024-03-10', '2027-03-10', 'Assigned'),
    ('AST-2002', 'E102', 'Laptop', 'MacBook Pro 14" M4 Pro', 'MBP-4410-B2', '2025-01-12', '2028-01-12', 'Assigned'),
    ('AST-2003', 'E102', 'Monitor', 'Dell UltraSharp U2723QE 27"', 'DL-8821-M4', '2025-01-15', '2028-01-15', 'Assigned'),
    ('AST-2004', 'E103', 'Laptop', 'ThinkPad X1 Carbon Gen 12', 'TP-3029-C3', '2024-06-22', '2027-06-22', 'Assigned'),
    ('AST-2005', 'E104', 'Laptop', 'MacBook Pro 16" M3 Pro', 'MBP-7712-D4', '2024-09-01', '2027-09-01', 'Assigned'),
    ('AST-2006', 'E105', 'Laptop', 'MacBook Air 15" M3', 'MBA-5102-E5', '2024-07-05', '2027-07-05', 'Assigned'),
    ('AST-2007', 'E106', 'Security Key', 'YubiKey 5C NFC (Primary)', 'YK-2209-F6', '2023-02-25', '2026-12-31', 'Assigned'),
    ('AST-2008', 'E109', 'Laptop', 'ThinkPad P16s Gen 3', 'TP-6650-G9', '2024-08-14', '2027-08-14', 'Assigned'),
    ('AST-2009', 'E111', 'Laptop', 'Framework Laptop 16', 'FW-1920-H1', '2024-05-01', '2027-05-01', 'Assigned'),
    ('AST-2010', 'E115', 'Laptop', 'MacBook Air 13" M3', 'MBA-9045-K5', '2026-09-01', '2029-09-01', 'Assigned')
ON CONFLICT (asset_id) DO NOTHING;

INSERT INTO tickets (
    ticket_id, employee_id, category, priority, title, description, status
) VALUES
    ('TKT-1001', 'E102', 'IT', 'medium', 'VPN disconnects every 30 minutes', 'WireGuard VPN client drops connection on macOS after idle.', 'In Progress'),
    ('TKT-1002', 'E105', 'HR', 'low', 'Update emergency contact details', 'Requesting HR portal access to update emergency phone.', 'Open'),
    ('TKT-1003', 'E115', 'IT', 'high', 'Request Docker Desktop license', 'Need Pro license approved for local dev containers.', 'Open')
ON CONFLICT (ticket_id) DO NOTHING;

-- =============================================================
-- Least-Privilege Read-Only Role for MCP Query Tools
-- =============================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'helpdesk_reader') THEN
        CREATE ROLE helpdesk_reader LOGIN PASSWORD 'reader_secret';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE helpdesk TO helpdesk_reader;
GRANT USAGE ON SCHEMA public TO helpdesk_reader;
GRANT SELECT ON employees, leave_balances, it_assets, tickets TO helpdesk_reader;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public FROM helpdesk_reader;
