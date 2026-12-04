# Frontend Design Direction

Status: Phase 1 design direction for phase 3. ProspectOS must look and feel like a
premium B2B SaaS product from RayneOps, not a generic AI dashboard template.

## 1. Brand inputs

Source: RayneOps corporate site and RayneOps-Web brand specification
(`GTM Company/RayneOps-Web/BRAND_GUIDELINES.md`). Use for identity only; do not
copy page layouts.

| Token | Value | Use |
|---|---|---|
| Obsidian | `#0B1020` | Dark surfaces, primary text on light |
| Glacier White | `#F6F8FC` | App background |
| Surface | `#FFFFFF` | Cards, panels |
| Electric Cobalt | `#2563EB` | Primary action, links, active nav |
| Intelligence Teal | `#23C8B5` | Status/accent on dark, agent activity |
| Slate | `#8794AB` | Muted text on dark |
| Muted text | `#4A5670` | Secondary text on light |
| Border | `rgba(11,16,32,0.08)` | Hairlines |
| Success | `#137A4A` | Positive states |
| Warning | `#8A4B0B` | Configuration/attention |
| Error | `#B42318` | Failures |
| Human control | `#0E8F80` | Approval/handoff accents |

Typography: **Space Grotesk** for display and page headings; **Inter** for UI and
body. Load with `next/font/google`, `display: swap`.

Radius: inputs 8px, buttons 10px, cards 12px, feature panels 16px. Shadows are
soft and restrained. Spacing on the Tailwind scale; page gutters 16/24/32px.

## 2. Application shell

- Left sidebar: logo + product mark, workspace selector, primary navigation
  (Overview, Intelligence HQ, Prospecting HQ, Outreach HQ, Pipeline HQ, Analytics
  HQ, Agent Activity, Settings). Collapsible on desktop, drawer on mobile.
- Top bar: breadcrumbs, global search trigger (`Cmd/Ctrl+K`), notifications,
  help, user menu.
- Main content: max width 1440px, 12-column grid on desktop, single column on
  mobile. Sticky page header with title, description, primary action.
- Secondary tabs for sections inside a workspace.
- Persistent system state: workspace selector, provider configuration warnings,
  background task indicator.

## 3. Visual language

- Light-first. Dark `theme-obsidian` sections only for auth/onboarding hero and
  selected feature panels, not whole application pages.
- Cobalt is the action color; teal is an accent and agent-status color. Do not
  flood the UI with gradients. One subtle atmospheric gradient is allowed on the
  auth/onboarding hero.
- Data-dense screens use white surfaces, hairline borders, and clear typographic
  hierarchy rather than card-on-card nesting.
- Tables: sticky header, row hover, compact density option, right-aligned numeric
  columns, status pills, sortable headers, filter bar above.
- Charts: simple CSS/SVG bars, lines, and funnel bars from real API data. No
  decorative chart libraries, no fake series, no random data.

## 4. Component standards

Generic components in `src/components/ui/`: Button, IconButton, Input, Textarea,
Select, Combobox, Checkbox, Switch, Badge, StatusPill, Card, Panel, Table,
DataTable, Pagination, Tabs, Dialog, Drawer, DropdownMenu, Tooltip, Toast,
EmptyState, ErrorState, Skeleton, StatCard, PageHeader, Breadcrumbs, FilterBar,
ProgressBar, Avatar, Alert, ConfirmDialog, CodeBlock, Timeline.

Feature components by domain under `src/components/<domain>/`. Keep pages as
composition; no page file over ~250 lines where avoidable.

Rules:

- Every interactive control has a visible focus ring and keyboard support.
- Loading uses skeletons that match the final layout; not spinners everywhere.
- Empty states explain what to do next and link to the action.
- Errors show the server message, request id where available, and a retry.
- Destructive actions use ConfirmDialog with explicit consequences.
- Status colors are consistent across workstreams (draft/neutral, running/cobalt,
  waiting approval/amber, success/green, failed/red, suppressed/slate).
- No placeholder buttons, dead links, or navigation that does not resolve.

## 5. Accessibility

- WCAG 2.2 AA target: contrast, focus, labels, error association, keyboard,
  reduced motion, semantic landmarks.
- Sidebar and dialogs trap focus appropriately; Escape closes.
- Tables use proper `<th scope>` and captions.
- Charts have text summaries and accessible names.
- Color is never the only signal; pair with text/icon.
- Test at 375, 768, 1280, 1440 widths.

## 6. Page inventory

Authentication: `/login`, `/register`, `/forgot-password`, `/reset-password`.

Onboarding: `/onboarding` with steps: business website/description, review
extracted profile, target markets, ICP generation, review/confirm, finish.

App: `/overview`, `/intelligence` (+ business, research, research/[id],
competitors, icps, icps/[id], segments, signals), `/prospecting` (+ discover,
companies, companies/[id], contacts/[id], leads, leads/[id], lists, lists/[id]),
`/outreach` (+ campaigns, campaigns/new, campaigns/[id], campaigns/[id]/review,
templates, sending-accounts, suppressions), `/pipeline` (+ inbox, inbox/[id],
opportunities, meetings, meetings/[id], activities), `/analytics` (+ prospecting,
outreach, pipeline, costs, ai), `/agents` (+ [id], approvals), `/settings`
(+ profile, account, workspace, security, integrations, ai, notifications).

## 7. Workstream UX requirements

- **Intelligence:** start research with explicit sources; show run progress and
  evidence vs inference; ICP editor with version history and diff-like context.
- **Prospecting:** provider status banner; discovery form with provider choice;
  filters; lead detail with score breakdown and source/freshness; list management
  and bulk add to campaign.
- **Outreach:** campaign wizard with audience, sequence, template, personalization
  preview, review, approval; clear blocked states for missing sending account or
  kill switch; delivery monitoring.
- **Pipeline:** kanban by stage with real counts; conversation inbox with reply
  classification and confidence; opportunity detail; meetings with ICS download.
- **Analytics:** date range, real aggregates, funnel, cost cards with
  "unknown pricing" handling, empty states.
- **Agents:** registry, run list, run detail with steps, tool activity, errors,
  approvals; never show secrets or raw tool payloads that contain credentials.

## 8. Honesty in UI

- Unconfigured integrations show "Needs configuration" with a link to settings;
  no fake success toast.
- Empty data shows zeros and an action, not invented charts.
- AI outputs are labeled as generated; evidence and inference are visually
  distinct.
- Campaign launch always shows a review screen and requires explicit approval.
- A disabled action explains why (permission, missing provider, kill switch).
