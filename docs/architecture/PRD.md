# Product Requirements Document (PRD) — AttendVision AI

## 1. Objective
**AttendVision AI** is a multi-tenant, enterprise college attendance platform supporting Android, iOS, responsive Faculty/HOD/Admin web portals, FastAPI backend, independent Computer Vision service, centralized PostgreSQL + pgvector database, 1:1 facial verification, multi-layer anti-spoofing, foreground GPS geofencing, rotating classroom QR/BLE proximity verification, analytics, and audited workflows.

## 2. Roles & Permissions (Server-Side RBAC)
- **Student**: Profile, consent-gated face enrollment, timetable, active sessions, presence verification, live facial check-in, subject/monthly history, shortage calculator, notifications, correction & leave requests, privacy controls, template deletion, non-biometric alternative.
- **Faculty**: Assigned subjects/sections only; create/start/pause/close sessions; rotating classroom QR; live counts & failed attempts; audited manual override with mandatory reason; review corrections; export reports; suspicious activity alerts.
- **HOD**: Department analytics, shortage monitoring, faculty activity, exceptional corrections, department reports.
- **College Admin**: Institutions/campuses/departments/programs/years/semesters/sections/classrooms/geofences/beacons/subjects/timetables, CSV/Excel student import, attendance & biometric policies, security events, institution reports, retention & deletion requests.
- **Super Admin**: Multi-institution management with strict tenant isolation.

## 3. Core Non-Functional Targets
- **Dev Hardware**: Intel Core i5 11th Gen, 8 GB RAM (cloud-first + lightweight local CPU mode).
- **Concurrency Goal**: Designed for up to 500 concurrent attendance submissions (measured via load test before claiming achievement).
- **Privacy**: UTC storage, `Asia/Kolkata` display timezone, no continuous GPS tracking, no mass surveillance / 1:N classroom scanning, raw facial photos discarded after processing.
- **Accessibility**: Keyboard navigation, ARIA labels, dark/light themes, reduced motion, accessible liveness challenge alternatives.
