import { beforeEach, describe, expect, it, vi } from 'vitest'

function mockMatchMedia(matches: boolean) {
  window.matchMedia = ((query: string) => ({
    matches,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia
}

beforeEach(() => {
  localStorage.clear()
  vi.resetModules()
})

describe('useThemeStore', () => {
  it('defaults to dark mode when the OS prefers dark and nothing is persisted', async () => {
    mockMatchMedia(true)
    const { useThemeStore } = await import('./themeStore')

    expect(useThemeStore.getState().mode).toBe('dark')
  })

  it('defaults to light mode when the OS prefers light and nothing is persisted', async () => {
    mockMatchMedia(false)
    const { useThemeStore } = await import('./themeStore')

    expect(useThemeStore.getState().mode).toBe('light')
  })

  it('toggleMode flips the mode', async () => {
    mockMatchMedia(false)
    const { useThemeStore } = await import('./themeStore')

    useThemeStore.getState().toggleMode()
    expect(useThemeStore.getState().mode).toBe('dark')

    useThemeStore.getState().toggleMode()
    expect(useThemeStore.getState().mode).toBe('light')
  })

  it('persists an explicit choice across a fresh store instance, overriding the OS default', async () => {
    mockMatchMedia(false)
    const { useThemeStore } = await import('./themeStore')
    useThemeStore.getState().toggleMode()
    expect(useThemeStore.getState().mode).toBe('dark')

    // Simulate a page reload: fresh module registry, OS preference now
    // says light, but the persisted explicit choice should still win.
    vi.resetModules()
    mockMatchMedia(false)
    const { useThemeStore: reloadedStore } = await import('./themeStore')

    expect(reloadedStore.getState().mode).toBe('dark')
  })
})
