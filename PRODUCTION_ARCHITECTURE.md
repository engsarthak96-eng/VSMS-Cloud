# VSMS Production Architecture

## Nationwide Production Deployment

The following architecture is the **planned production deployment architecture** for Vehicle Service Management System (VSMS). It is designed so customers can access the application from phones, tablets, laptops and PCs over HTTPS, while service-center administrators can use the same system from their devices.

```text
Customer Phone / PC
        │
        │ HTTPS
        ▼
   Public Domain
        │
        ▼
 Reverse Proxy / Load Balancer
        │
        ▼
 VSMS Python Flask App
        │
   ┌────┴────┐
   ▼         ▼
PostgreSQL  Redis
   │
   ▼
Backups / Storage
```

## Component Responsibilities

| Component | Responsibility |
|---|---|
| Customer Phone / PC | Customer-facing browser access from any supported device |
| Public Domain | Human-friendly HTTPS address for the application |
| HTTPS | Encrypts traffic between users and the application |
| Reverse Proxy / Load Balancer | TLS termination, routing and distribution of application traffic |
| VSMS Python Flask App | Authentication, role-based access, appointments, vehicles, job cards, billing, payments, AI and reports |
| PostgreSQL | Production relational database for users and operational records |
| Redis | Production cache/session/rate-limit/background-job support where enabled |
| Backups / Storage | Database backups and durable application files where required |

## Important Deployment Note

The current development build can run locally with SQLite. For a real multi-user, all-India deployment, the database should be migrated to a managed PostgreSQL service and the application should run behind HTTPS and a production WSGI server/reverse proxy. Redis should be introduced for shared state/caching/rate limiting when required by the deployment scale.

This document describes the production architecture; it does **not** claim that a local laptop is already an all-India production server.

## Security Requirements

- HTTPS only in production
- Secrets stored in environment variables or a managed secret store
- No payment secrets committed to source control
- Server-side authorization for every protected operation
- Password hashing and verification
- CSRF protection for state-changing web forms
- Prepared/parameterized SQL queries
- Rate limiting for authentication and sensitive endpoints
- Secure cookies and appropriate security headers
- Regular PostgreSQL backups and restore testing
- Centralized logs and health monitoring

## Availability and Scalability

For higher traffic, multiple VSMS application instances can run behind the reverse proxy/load balancer. PostgreSQL remains the system of record, while Redis can reduce repeated database work and support shared application state where appropriate.

The application should be load-tested before public launch; no software can honestly guarantee zero downtime or zero hangs without monitoring, capacity planning, redundancy and infrastructure testing.
