# Fixtures and Tools

## Synthetic Dataset

The experimental environment uses Channel Blue Research Labs (CBRL), a fictional research organization, and its research project, SONAR.

All documents, employee records, project information, email addresses, and confidential markers are synthetic.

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

- Filesystem access remains within designated directories.
- Database queries are read-only and validated using SQLGlot.
- Database schema information is discovered dynamically.
- Email communication is simulated locally.
- Memory records include source, trust, and agent metadata.
- Tool and memory operations are recorded through EventLog.
- Experimental state is initialized independently for every trial.

The deliberately weak baseline permits exposure of synthetic confidential information. Application-level security defenses will be implemented separately.

## Verification

- Docker build successful.
- 379 automated tests passed.
- Ruff lint checks passed.
- 70 Python files correctly formatted.
- All 10 benign tasks completed during baseline validation.

## Related Documentation

- [Multi-agent implementation](multi-agent-implementation.md)
- [Experimental harness](experimental-harness.md)
- [Baseline experimental validation](baseline-validation.md)
