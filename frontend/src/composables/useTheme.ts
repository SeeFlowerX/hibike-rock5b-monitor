import { readonly, shallowRef, watch } from 'vue'
import type { HibikeTheme } from '@/types/telemetry'

const STORAGE_KEY = 'hibike-theme'

function readInitialTheme(): HibikeTheme {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'dark' || saved === 'light') return saved
  } catch {
    // ignore storage access errors
  }
  return 'light'
}

const _theme = shallowRef<HibikeTheme>(readInitialTheme())

function applyDomTheme(next: HibikeTheme): void {
  if (typeof document === 'undefined') return
  document.documentElement.setAttribute('data-theme', next)
  const meta = document.getElementById('hibike-theme-color')
  if (meta) {
    meta.setAttribute('content', next === 'dark' ? '#0B1324' : '#FAF6EE')
  }
}

export function useTheme() {
  watch(
    _theme,
    (val) => {
      applyDomTheme(val)
      try {
        localStorage.setItem(STORAGE_KEY, val)
      } catch {
        // ignore quota/private mode errors
      }
    },
    { immediate: true },
  )

  function setTheme(next: HibikeTheme): void {
    _theme.value = next
  }

  function toggleTheme(): void {
    _theme.value = _theme.value === 'light' ? 'dark' : 'light'
  }

  return {
    theme: readonly(_theme),
    setTheme,
    toggleTheme,
  }
}
