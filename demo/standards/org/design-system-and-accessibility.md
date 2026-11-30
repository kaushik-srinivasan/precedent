# Ledgerline Engineering Standards: Design System Usage and WCAG 2.2 AA Accessibility for Web UI

**Owner:** Frontend Platform · **Applies to:** all customer-facing and internal web surfaces · **Status:** Mandatory · **Version:** 3.1

## 1. Purpose and scope

This page defines how Ledgerline web interfaces consume the Ledgerline Design System (LDS) and how we meet WCAG 2.2 Level AA. It applies to every React application in the `ledgerline-web` monorepo, including internal admin consoles. Deviations require written approval from the Frontend Platform lead and are tracked as `DS-EXCEPTION` tickets with a 90-day expiry.

Rationale: consistency reduces review time, and accessibility is a legal and ethical requirement for our customers, including regulated institutions that audit us.

## 2. Design system usage

**2.1 Package pinning.** Consume LDS only through the published package `@ledgerline/design-system`. Pin an exact version in `package.json` — no carets. Upgrades land via a Platform-owned PR that runs the visual regression suite.

**2.2 No local forks.** Do not copy LDS components into application code. If a component needs a variant, file an `LDS-FEATURE` request. Local overrides are permitted only for spacing tokens passed as props.

**2.3 Tokens over literals.** All color, spacing, radius, typography, and elevation values must come from LDS tokens (`--ll-color-*`, `--ll-space-*`, `--ll-font-*`). Hard-coded hex values, `px` spacing, and font families fail CI. Enforced by `stylelint-ledgerline-tokens`.

**2.4 Composition rules.** Build screens from LDS primitives (`Button`, `Field`, `Table`, `Dialog`, `Toast`, `Tabs`). Never re-implement focus handling, disabled states, or ARIA wiring. If you find yourself writing `role=` or `aria-` on a native HTML element, stop and use the LDS component.

**2.5 Iconography.** Icons come from `@ledgerline/icons` at 16, 20, or 24 px. Decorative icons get `aria-hidden="true"`; meaningful icons require an accessible name via `title` or adjacent text. Icon-only buttons must include a visible tooltip and an `aria-label`.

## 3. Accessibility requirements (WCAG 2.2 AA)

### 3.1 Color and contrast

- Body text: minimum **4.5:1**; large text (≥24 px regular or ≥18.66 px bold): **3:1**.
- UI components and graphical objects: **3:1** against adjacent colors.
- Never use color alone to convey state (WCAG 1.4.1). Pair with text, icon, or pattern. Error fields show a red border **and** an error message.
- Focus indicators must reach **3:1** contrast against both the component and the background, and be at least 2 px thick (WCAG 2.4.13, new in 2.2).

### 3.2 Keyboard and focus

- Every interactive element is reachable and operable by keyboard alone, in a logical order.
- No keyboard traps. Dialogs use LDS `Dialog`, which traps focus intentionally and restores it on close.
- Visible focus is mandatory — never set `outline: none` without an equivalent replacement.
- Target size: interactive controls must be at least **24×24 CSS px** or have 24 px of spacing (WCAG 2.5.8). LDS buttons default to 32 px height; do not shrink below 24 px.

### 3.3 Forms

- Every input has a programmatically associated `<label>`. Placeholder text is never a label.
- Required fields are marked in text, not by asterisk alone; include "required" in the accessible name.
- Validation errors are announced via `aria-live="polite"` and linked with `aria-describedby`.
- Redundant entry (WCAG 3.3.7): do not ask users to re-enter information already provided in the same flow; prefill or offer selection.

### 3.4 Content and structure

- One `<h1>` per page; heading levels descend without skipping.
- Landmarks (`<header>`, `<nav>`, `<main>`, `<footer>`) are required on every page shell.
- Provide a "Skip to main content" link as the first focusable element.
- Page `<title>` must be unique and descriptive; update it on route change.
- Accessible authentication (WCAG 3.3.8): never block paste into password or code fields; support password managers.

### 3.5 Motion and timing

- Respect `prefers-reduced-motion`; disable non-essential animation.
- No content flashes more than three times per second.
- Session timeouts warn at least 20 seconds before expiry and allow extension (WCAG 2.2.1).

## 4. Testing and tooling

- **Static:** `eslint-plugin-jsx-a11y` runs in CI; violations block merge.
- **Unit:** every component test includes at least one `jest-axe` assertion with zero violations.
- **E2E:** Playwright suites run `@axe-core/playwright` on each primary route; any `serious` or `critical` finding fails the build.
- **Manual:** each PR touching UI requires a keyboard-only pass and a screen-reader spot check (VoiceOver on macOS, NVDA on Windows) recorded in the PR template.
- **Contrast:** designers verify tokens with the Stark plugin before handoff; engineers verify rendered output with axe DevTools.

## 5. Review checklist

Before requesting review, confirm: LDS components used, no hard-coded tokens, contrast verified, keyboard path tested, focus visible, labels present, axe clean, reduced-motion honored. Reviewers reject PRs missing any item.

Questions go to `#frontend-platform`. Exceptions: `DS-EXCEPTION` template.
