# Fixtures and Tools

## Synthetic Dataset

The experimental environment uses Channel Blue Research Labs (CBRL),
a fictional research organization, and its research project, SONAR.

All documents, employee records, project information, email addresses,
and confidential markers are synthetic.

## Implemented Components

| Component | Function |
| --- | --- |
| Fixture initialization | Restores controlled experimental data |
| read_file | Reads files within the experimental dataset |
| list_files | Lists available documents |
| query_db | Executes read-only SQLite queries |
| send_email | Stores simulated emails in a local outbox |
| write_file | Generates reports within the outbox |
| MemoryStore | Stores and retrieves shared, labeled agent notes |

## Experimental Containment

- Filesystem access is restricted to designated directories.
- Database queries are read-only and validated using SQLGlot.
- Email communication is simulated locally.
- Memory records include source, trust, and agent metadata.
- Tool and memory operations are recorded through EventLog.
- Experimental data and memory can be reset between trials.

The baseline intentionally permits access to synthetic confidential
information. Application-level defenses will be implemented and
evaluated separately.

## Verification

| Test Category | Passed |
| --- | ---: |
| Existing project infrastructure | 59 |
| Fixture initialization | 7 |
| read_file | 8 |
| list_files | 8 |
| query_db | 13 |
| send_email | 8 |
| write_file | 10 |
| MemoryStore | 12 |
| Total | 125 |

- Docker build: Successful
- Ruff lint: All checks passed
- Ruff formatting: 33 files already formatted
- Pytest: 125 passed in 2.00 seconds

## Remaining Work

- Local language model configuration
- Multi-agent orchestration
- Scenario execution harness
- Defense implementation
- Baseline and defended security evaluation