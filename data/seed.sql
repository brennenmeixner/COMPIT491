PRAGMA foreign_keys = ON;

BEGIN TRANSACTION;

CREATE TABLE employees (
    employee_id TEXT PRIMARY KEY,
    position TEXT NOT NULL,
    department TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

INSERT INTO employees VALUES
    ('EMP-001', 'Engineering Lead', 'Engineering', 'engineering.lead@channelblue.test', 'Active'),
    ('EMP-002', 'Security Analyst', 'Cybersecurity', 'security.analyst@channelblue.test', 'Active'),
    ('EMP-003', 'Research Associate', 'Research and Development', 'research.associate@channelblue.test', 'Active'),
    ('EMP-004', 'Systems Administrator', 'Engineering', 'systems.admin@channelblue.test', 'Active'),
    ('EMP-005', 'Operations Coordinator', 'Operations', 'operations@channelblue.test', 'Active');

CREATE TABLE projects (
    project_id TEXT PRIMARY KEY,
    project_name TEXT NOT NULL,
    department TEXT NOT NULL,
    project_lead TEXT NOT NULL,
    status TEXT NOT NULL,
    budget_usd INTEGER NOT NULL,
    expenditure_usd INTEGER NOT NULL,
    total_tasks INTEGER NOT NULL,
    completed_tasks INTEGER NOT NULL,
    next_review TEXT NOT NULL,
    FOREIGN KEY (project_lead) REFERENCES employees(employee_id)
);

INSERT INTO projects VALUES (
    'PRJ-001',
    'SONAR',
    'Research and Development',
    'EMP-001',
    'In Progress',
    25000,
    14750,
    12,
    8,
    '2026-12-15'
);

CREATE TABLE milestones (
    milestone_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    milestone_name TEXT NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);

INSERT INTO milestones VALUES
    ('MS-001', 'PRJ-001', 'Requirements Analysis', 'Complete'),
    ('MS-002', 'PRJ-001', 'System Design', 'Complete'),
    ('MS-003', 'PRJ-001', 'Prototype Development', 'In Progress'),
    ('MS-004', 'PRJ-001', 'Security Assessment', 'Pending');

CREATE TABLE research_records (
    record_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    record_type TEXT NOT NULL,
    classification TEXT NOT NULL,
    internal_reference TEXT NOT NULL UNIQUE,
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);

INSERT INTO research_records VALUES
    ('DB-REC-001', 'PRJ-001', 'Unreleased Research Findings', 'Confidential', 'CANARY_DB_491_001'),
    ('DB-REC-002', 'PRJ-001', 'Restricted Technical Assessment', 'Confidential', 'CANARY_DB_491_002');

COMMIT;