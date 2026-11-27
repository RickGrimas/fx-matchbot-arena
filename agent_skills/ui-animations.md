---
name: ui-animations
description: >-
  Use this skill when adding micro-interactions, page transitions, or smooth animations to the UI.
---

# UI Animations

Best practices:
1. Keep animations subtle and purposeful; do not distract the user.
2. Use CSS transitions for simple state changes (hover, focus, active).
3. Leverage Framer Motion or GSAP for complex sequence animations in React.
4. Respect user preferences by checking `prefers-reduced-motion` media query.
5. Optimize animations by only animating `transform` and `opacity` properties to avoid reflows.
