import { readonly, shallowRef, watch } from 'vue'
import type { HibikeLocale } from '@/types/telemetry'

const STORAGE_KEY = 'hibike-lang'

function readInitialLocale(): HibikeLocale {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'zh' || saved === 'ja' || saved === 'en') return saved
  } catch {
    // ignore storage errors
  }
  return 'zh'
}

const _locale = shallowRef<HibikeLocale>(readInitialLocale())

function applyDomLang(loc: HibikeLocale): void {
  if (typeof document === 'undefined') return
  const htmlLang = loc === 'zh' ? 'zh-CN' : loc === 'ja' ? 'ja' : 'en'
  document.documentElement.setAttribute('lang', htmlLang)
  document.documentElement.setAttribute('data-lang', loc)
}

export function useLocale() {
  watch(
    _locale,
    (loc) => {
      applyDomLang(loc)
      try {
        localStorage.setItem(STORAGE_KEY, loc)
      } catch {
        // ignore quota/private mode errors
      }
    },
    { immediate: true },
  )

  function setLocale(next: HibikeLocale): void {
    _locale.value = next
  }

  return {
    locale: readonly(_locale),
    setLocale,
  }
}
