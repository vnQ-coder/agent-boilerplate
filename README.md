# Agent Boilerplate — Production-Ready AI Agent Starter Kit

The most comprehensive collection of AI agent frameworks, skills, MCP servers, and slash commands for building production-grade AI products in 2026 — from idea to shipped in hours, not weeks.

Built for engineers who use **Claude Code subscription** (fixed cost, no per-token charges in the IDE) and want to **optimize API token costs** when building the actual product.

---

## The Core Idea

This repo is your AI engineering team. Every specialist lives here — architect, frontend, backend, database, QA, security, mobile, desktop, extension, and every major platform integration. You activate them with a single slash command.

```
Your idea → /plan → specialists build it → /ship → live product
```

No mocks. No placeholders. No assumptions. Always latest versions. Real databases. Real APIs.

---

## Real Scenario: Building a SaaS Product End-to-End

Let's build **"ListingAI"** — a SaaS that takes a product photo, writes optimized eBay + Shopify listings using AI, charges sellers with Stripe, and sends order updates via WhatsApp.

This is a real, shippable product. Here is every step using this boilerplate.

---

### Step 1 — Plan the entire product architecture

```
/plan build a SaaS that turns product photos into eBay + Shopify listings,
      charges with Stripe subscriptions, sends WhatsApp notifications on sales
```

The Planner specialist responds with:
- Full system architecture diagram
- Which specialists handle which parts
- Database schema outline
- API surface area
- Deployment strategy
- Estimated complexity per module

No code yet. Just a clear, FAANG-level plan you can review and approve.

---

### Step 2 — Design the system architecture

```
/architect decide between monorepo vs separate repos, choose between
           Fastify vs FastAPI, design the auth flow, define the service boundaries
```

The Architect outputs:
- Architecture Decision Records (ADRs) for every major choice
- Trade-off analysis with concrete reasons
- Final tech stack decision with justification
- Service boundary definitions

---

### Step 3 — Design the UI first (from Figma or from scratch)

If you have a Figma file:
```
/figma convert this Figma design [URL] into pixel-perfect Next.js components
       with exact Tailwind values, Shadcn components, and dark mode
```

If you're starting from scratch:
```
/frontend build the listing creation page: drag-drop photo upload,
          AI-generated title/description preview, publish to eBay/Shopify buttons,
          pricing input with Stripe subscription gate
```

The Frontend specialist:
1. Runs `npx shadcn@latest add` for every needed component (always latest)
2. Reads exact values from Figma via MCP (zero guessing)
3. Writes TypeScript strict mode, no `any`, Zod for all form validation
4. Adds WCAG AA accessibility on every component
5. Implements loading states, error boundaries, optimistic UI

---

### Step 4 — Build the backend API

```
/backend build the listings API: POST /listings/generate accepts image + metadata,
         calls Claude Vision to extract product details, generates optimized titles
         and descriptions for eBay and Shopify, returns structured JSON.
         Add rate limiting per user plan tier.
```

The Backend specialist:
- Builds the Fastify route with Zod request/response schemas
- Integrates Claude Vision for image analysis
- Validates all env vars on startup (never crashes silently)
- Returns typed errors, never generic 500s
- Adds rate limiting middleware per subscription tier

---

### Step 5 — Set up the database

```
/database design the schema for: users, listings, subscriptions, webhook_events.
         Add indexes for all query patterns. Make every migration reversible.
```

The Database specialist:
- Uses Drizzle ORM with PostgreSQL (never raw SQL strings)
- Creates reversible `up.sql` / `down.sql` for every migration
- Runs `explain()` on every query pattern to verify index coverage
- Sets all timestamps to UTC
- Adds a `test_` schema prefix for integration tests

---

### Step 6 — Wire up Stripe payments

```
/stripe add subscription billing: Free (5 listings/mo), Pro ($29/mo, unlimited),
        Enterprise ($199/mo, API access). Handle webhook events for
        subscription created, updated, cancelled, payment failed.
```

`skills/stripe_skill.py` provides:
```python
from skills.stripe_skill import (
    create_customer,
    create_subscription,
    create_checkout_session,
    verify_webhook,
    handle_webhook_event,
)

# Create checkout session for Pro plan
session = create_checkout_session(
    customer_id=user.stripe_customer_id,
    price_id="price_pro_monthly",
    success_url="https://app.com/dashboard?upgraded=true",
    cancel_url="https://app.com/pricing",
)
```

The specialist handles:
- Subscription lifecycle (create, upgrade, downgrade, cancel)
- Failed payment retry with automatic dunning emails
- Webhook signature verification (never trust unverified payloads)
- Proration for mid-cycle upgrades

---

### Step 7 — Publish to eBay and Shopify

```
/ebay build the eBay listing publisher: lookup correct category ID,
      create inventory item, set price + quantity, publish offer,
      handle rate limits with exponential backoff
```

```
/shopify sync published listings to Shopify store: create product with variants,
         upload images, set inventory, handle webhook for order created
```

`skills/ebay_skill.py` and `skills/shopify_skill.py` handle:
- OAuth token management with automatic refresh (eBay tokens expire in 2 hours)
- Sandbox vs production switching via `EBAY_ENV`
- Category validation before publishing (wrong category = immediate removal)
- Shopify webhook HMAC verification

---

### Step 8 — Send WhatsApp notifications on sales

```
/meta build WhatsApp notifications: send order confirmation on Shopify webhook,
      send shipping update with tracking link, use approved message templates
      for transactional messages
```

`skills/meta_skill.py`:
```python
from skills.meta_skill import wa_send_template

# Triggered by Shopify order webhook
wa_send_template(
    to_phone="+14155552671",
    template_name="order_confirmation",
    language_code="en_US",
    components=[
        {"type": "body", "parameters": [
            {"type": "text", "text": order["name"]},
            {"type": "text", "text": format_price(order["total_price"])},
        ]}
    ],
)
```

---

### Step 9 — Build the mobile app

```
/mobile build the iOS + Android app: camera capture to listing flow,
        subscription status screen, push notifications for sales,
        offline-first with MMKV local storage
```

The Mobile specialist:
- Uses Expo SDK (managed workflow, latest version)
- Expo Router for file-based navigation (same pattern as Next.js)
- NativeWind v4 for styling (consistent with web)
- JWT in SecureStore (never AsyncStorage for auth tokens)
- EAS Build config for automated App Store / Play Store submission

---

### Step 10 — Write tests (no mocks, real databases)

```
/qa write tests for: listing generation API, Stripe webhook handling,
    eBay publish flow, WhatsApp template sending. Use real test DB,
    real Stripe test mode, real eBay sandbox. No mocks.
```

The QA specialist:
- Connects to a real PostgreSQL test schema (`test_listingai`)
- Uses Stripe test mode keys (not mocked `stripe.checkout`)
- Hits eBay Sandbox API (`api.sandbox.ebay.com`)
- Writes Vitest for the frontend, Pytest for the backend
- Minimum 80% coverage on business logic
- E2E with Playwright for critical user flows

---

### Step 11 — Security audit

```
/security audit the entire codebase: OWASP Top 10, secrets exposure,
          injection vulnerabilities, auth token storage, webhook verification
```

The Security specialist checks:
- SQL injection via Drizzle ORM (no raw queries)
- XSS via React (no `dangerouslySetInnerHTML`)
- CSRF protection on state-changing endpoints
- Stripe webhook signature verified before processing
- eBay/Shopify/Meta webhook HMAC verified
- JWT secret length and rotation policy
- No secrets in logs or error messages
- Rate limiting on all public endpoints

---

### Step 12 — Ship it

```
/ship deploy ListingAI to production: Vercel for frontend, Railway for backend,
      set up GitHub Actions CI/CD, configure Sentry for error tracking,
      Langfuse for LLM observability
```

The Ship specialist:
- Creates GitHub Actions workflow: test → lint → typecheck → deploy
- Configures Vercel project with environment variables
- Sets up Railway service with health checks and auto-scaling
- Creates Sentry project with source maps
- Sets up Langfuse for tracking LLM costs and latency per user

---

## From Idea to Shipped — Time Breakdown

| Phase | Slash Command | Time Saved |
|---|---|---|
| Architecture | `/architect` | Weeks → 2 hours |
| UI components | `/frontend` + `/figma` | Days → 3 hours |
| Backend API | `/backend` | Days → 2 hours |
| Database schema | `/database` | Hours → 30 min |
| Stripe payments | `/stripe` | Days → 1 hour |
| eBay/Shopify integration | `/ebay` + `/shopify` | Weeks → 2 hours |
| WhatsApp notifications | `/meta` | Days → 1 hour |
| Mobile app | `/mobile` | Weeks → 4 hours |
| Tests | `/qa` | Days → 2 hours |
| Security | `/security` | Days → 1 hour |
| Deployment | `/ship` | Days → 1 hour |
| **Total** | | **Weeks → ~20 hours** |

---

## Token Cost Optimization

When you build the product and call the Anthropic API directly (not Claude Code), use the built-in cost optimizer to avoid paying for intelligence you don't need.

```python
from config.cost_optimizer import route_model, make_cached_system, CostTracker

# Auto-route: Haiku for classification, Sonnet for most tasks, Opus only for hard reasoning
model = route_model("extract product title from image metadata")
# → claude-haiku-4-5-20251001  ($0.80/M, not $15/M)

# Cache the system prompt — 90% cheaper after first call in a 5-min window
cached_system = make_cached_system(YOUR_LONG_SYSTEM_PROMPT)

# Track every dollar spent
tracker = CostTracker()
# ...after each API call:
tracker.record(response, model=model, task_label="listing_generation")
print(tracker.summary())
print(tracker.roi_vs_opus())
```

Run `/cost-review` anytime to get a full audit of every API call in the codebase — ranked by monthly savings — with exact copy-paste fixes.

### Real cost numbers

| Scenario | Without optimization | With optimization | Monthly saved |
|---|---|---|---|
| 1000 listings/day (generation) | $450/mo (Opus) | $90/mo (Sonnet) | **$360** |
| System prompt caching (2000 tokens) | $180/mo | $18/mo | **$162** |
| Bulk category classification | $24/mo (Sonnet) | $6.40/mo (Haiku + Batch) | **$17.60** |
| **Total** | **$654/mo** | **$114.40/mo** | **$540/mo** |

---

## Directory Structure

```
agent-boilerplate/
├── .claude/
│   ├── commands/              # Slash commands (free to use — Claude Code subscription)
│   │   ├── architect.md       # /architect
│   │   ├── backend.md         # /backend
│   │   ├── cost-review.md     # /cost-review  ← token cost audit
│   │   ├── database.md        # /database
│   │   ├── desktop.md         # /desktop  (Tauri v2 / Electron)
│   │   ├── ebay.md            # /ebay
│   │   ├── extension.md       # /extension  (Chrome/Firefox MV3)
│   │   ├── figma.md           # /figma
│   │   ├── frontend.md        # /frontend
│   │   ├── github-ops.md      # /github-ops
│   │   ├── latest.md          # /latest  (always check version before install)
│   │   ├── meta.md            # /meta  (WhatsApp, Instagram, Facebook)
│   │   ├── mobile.md          # /mobile  (Expo + React Native)
│   │   ├── plan.md            # /plan
│   │   ├── qa.md              # /qa
│   │   ├── review.md          # /review
│   │   ├── security.md        # /security
│   │   ├── ship.md            # /ship
│   │   ├── shopify.md         # /shopify
│   │   └── stripe.md          # /stripe
│   └── settings.json          # Hooks: auto-lint, typecheck, security block
├── config/
│   ├── models.py              # Model registry (Anthropic, OpenAI, Google)
│   └── cost_optimizer.py      # Route model, cache prompts, track costs, batch API
├── frameworks/
│   ├── langgraph/             # Stateful graph-based agents
│   ├── crewai/                # Multi-agent role-based teams
│   ├── autogen/               # AG2 conversational agents
│   ├── openai_agents/         # OpenAI Agents SDK
│   └── claude_agents/         # Claude Agent SDK (cost-optimized, prompt caching)
├── hooks/
│   ├── lint.sh                # Auto-runs ESLint + Ruff on every file write
│   ├── typecheck.sh           # Auto-runs tsc on every TypeScript change
│   └── security-check.sh      # Blocks dangerous Bash commands
├── pipelines/
│   └── multi_agent_pipeline.py  # Parallel + sequential pipelines (cost-optimized)
├── skills/
│   ├── mongodb.py             # Async Motor driver, CRUD, aggregations, transactions
│   ├── postgres.py            # asyncpg pool, paginate, migrations, soft delete
│   ├── shadcn.py              # Always-latest Shadcn component installer
│   ├── stripe_skill.py        # Payments, subscriptions, webhooks, refunds
│   ├── shopify_skill.py       # Admin + Storefront API, orders, fulfillment
│   ├── meta_skill.py          # WhatsApp, Instagram, Facebook, Meta Ads
│   ├── github_skill.py        # Repos, PRs, Actions, releases, webhooks
│   ├── ebay_skill.py          # Browse + Sell API, OAuth, inventory, orders
│   └── figma_skill.py         # Design tokens, CSS variables, Tailwind config
├── .mcp.json                  # 17 MCP servers (Stripe, GitHub, Shopify, eBay, Figma, Meta...)
├── .env.example               # All env vars documented
├── requirements.txt           # Pinned Python dependencies
└── CLAUDE.md                  # Team constitution — 19 specialists, rules, tech stack
```

---

## MCP Servers (auto-loaded by Claude Code)

These are configured in `.mcp.json` and available to every slash command automatically:

| MCP Server | What it gives Claude |
|---|---|
| `stripe` | Live Stripe API access — read customers, prices, subscriptions |
| `github` | Read/write repos, issues, PRs, Actions — official GitHub MCP |
| `shopify-dev` | Shopify documentation and API references |
| `shopify-admin` | Live Shopify Admin API access |
| `ebay` | eBay Browse + Sell API access |
| `figma` | Read exact Figma layer properties, export frames, read tokens |
| `whatsapp` | WhatsApp Cloud API messages and templates |
| `meta-ads` | Meta Ads Manager API |
| `playwright` | Real browser automation for E2E testing |
| `postgres` | Direct PostgreSQL query execution |
| `mongodb` | Direct MongoDB query execution |
| `brave-search` | Web search for latest versions and documentation |
| `filesystem` | Read/write project files |
| `memory` | Persistent memory across Claude Code sessions |
| `sequential-thinking` | Step-by-step reasoning for complex problems |
| `shadcn` | Shadcn component registry |
| `sentry` | Error tracking and issue management |

---

## Non-Negotiable Rules (enforced by hooks + CLAUDE.md)

**No mocks, ever.** Real test databases, real API sandboxes, real HTTP calls. Hooks block any attempt to bypass this.

**Always latest versions.** Run `/latest <package>` before every install. The hooks run `tsc` and linters on every file write to catch version drift immediately.

**Real implementations only.** No `TODO: implement`, no `return "mock"`, no `// placeholder`. Every function either works or throws a typed error.

**Token costs tracked.** Every call to the Anthropic API goes through `CostTracker`. You always know what you're spending and on which task.

---

## Quick Start

```bash
# 1. Clone
git clone <this-repo>
cd agent-boilerplate

# 2. Environment
cp .env.example .env
# Fill in the keys you need (only the platforms you'll use)

# 3. Python dependencies
pip install -r requirements.txt

# 4. Open in Claude Code
# All 19 slash commands and 17 MCP servers are ready immediately

# 5. Start with a plan
# In Claude Code, type:
/plan describe your product idea here
```

---

## Framework Selection Guide

```
Stateful multi-step workflows with checkpointing?   → LangGraph
Multi-agent teams (researcher, analyst, writer)?    → CrewAI or multi_agent_pipeline.py
Conversational multi-agent (agents talk to agents)? → AutoGen (AG2)
Fastest path to a working agent?                    → OpenAI Agents SDK
Long-horizon tasks, MCP-native, best with Claude?   → Claude Agent SDK (frameworks/claude_agents/)
TypeScript + MCP-native?                            → Mastra
```

---

## Security

- All API keys in `.env`, validated at startup by Pydantic
- Webhook signatures verified before processing (Stripe, Shopify, GitHub, Meta, eBay)
- Hooks block `rm -rf /`, `DROP DATABASE`, `git push --force origin main`
- No raw SQL — Drizzle ORM or parameterized queries only
- Sandboxed code execution via E2B (never `eval()` in production)
- JWT stored in SecureStore on mobile, HttpOnly cookies on web
