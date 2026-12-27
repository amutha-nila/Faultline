# Security notes

- Store secrets only in `.env`; never commit it. Rotate any credential that was accidentally committed.
- Use a unique strong workspace password. This local prototype is not an enterprise identity system.
- Keep Streamlit bound to localhost or behind a trusted TLS reverse proxy with access controls.
- CSV uploads are restricted by extension, byte size, schema, row count and numeric constraints.
- SQL uses parameterized statements. The ThingSpeak connector uses a fixed HTTPS host, numeric channel ID validation and request timeouts; it does not accept arbitrary URLs (SSRF control).
- External read keys are not persisted by the connector.
- The app does not execute uploaded files or retrieved payloads.
- SQLite WAL and persistent Docker volume are enabled; arrange encrypted backups separately.
- Before production use, add SSO, RBAC, CSRF protections, rate limits, central audit logs, TLS, secret manager, vulnerability scanning and penetration testing.
