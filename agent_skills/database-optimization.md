---
name: database-optimization
description: >-
  Use this skill when the user asks to optimize database queries, design schemas, or improve database performance.
---

# Database Optimization

Guidelines for optimizing databases:
1. Identify slow queries using EXPLAIN plans.
2. Add necessary indexes (B-Tree, Hash) on frequently queried columns.
3. Normalize schemas to reduce redundancy, but denormalize for read-heavy workloads if necessary.
4. Use connection pooling to manage database connections.
5. Implement caching strategies (Redis/Memcached) for frequent read operations.
