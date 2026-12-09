import '@testing-library/jest-dom/vitest'

// jsdom has no layout: report no size changes, charts render at their initial width.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}
