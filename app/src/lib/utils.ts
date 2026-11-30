import { clsx, type ClassValue } from 'clsx'
import { extendTailwindMerge } from 'tailwind-merge'

/** Fusion de classes qui connaît les espacements nommés du produit (`p-page-gutter`, `w-sidebar`…). */
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      spacing: ['table-row', 'table-row-compact', 'sidebar', 'side-panel', 'page-gutter'],
    },
  },
})

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
