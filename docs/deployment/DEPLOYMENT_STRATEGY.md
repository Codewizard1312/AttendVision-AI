# Deployment Strategy & Cost Guide

- **Dev (8 GB RAM laptop)**: Lightweight local mode (SQLite async + in-memory rate limit fallback + CPU vision) or Docker Compose. Zero cloud cost.
- **Staging**: Supabase Postgres free tier + Cloud Run (`services/api`, `services/vision` scale-to-zero) + Vercel Preview (`apps/web`).
- **Production**: Supabase Pro (~$25/mo), Cloud Run CPU-benchmarked (~$15-60/mo), Vercel Pro (~$20/mo), Upstash Redis (~$10/mo), FCM ($0), Apple Dev ($99/yr), Google Play ($25 one-time). *(Indicative; verify current pricing.)*
- **Approval Gate**: No paid provisioning, public deploys, destructive DB ops, or real biometric uploads without explicit user approval.
- **iOS Builds**: Require macOS/Xcode (or hosted macOS CI runner) + Apple Developer signing credentials.
