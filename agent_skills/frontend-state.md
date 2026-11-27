---
name: frontend-state
description: >-
  Use this skill for deciding on and implementing frontend state management solutions (Redux, Zustand, Context).
---

# Frontend State Management

Guidelines:
1. Keep component state local (useState) unless it needs to be shared globally.
2. Use Server State Management tools (React Query, SWR) for data fetching and caching.
3. Choose lightweight libraries like Zustand or Jotai for simple global state.
4. Use Redux Toolkit if complex state logic or time-travel debugging is required.
5. Avoid deeply nested state structures; normalize data if possible.
