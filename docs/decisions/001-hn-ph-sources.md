# Why HN + Product Hunt

We use two public sources that complement each other without auth complexity:

- **Hacker News (Algolia API)** — free, no token; strong traction/freshness signal (points, comments, launch posts).
- **Product Hunt** — optional GraphQL API when `PRODUCT_HUNT_TOKEN` is set; adds maker/team and launch metadata.

We explicitly avoided Crunchbase (paid/rate-limited) and Twitter (auth pain) for v1.

# Consequences

- Sourcing works out of the box with HN only.
- PH enrichment is best-effort when a token is provided.
- Domain-level deduplication merges signals from both sources.
