import type { CSSProperties } from 'react'
import { Toaster as Sonner, type ToasterProps } from 'sonner'
import { t } from '@/i18n'

/**
 * Zone des Toasts (Sonner, le Toast actuel de shadcn), thème clair.
 * Les messages sont annoncés par la zone `aria-live` de Sonner.
 */
function Toaster(props: ToasterProps) {
  return (
    <Sonner
      theme="light"
      position="bottom-right"
      containerAriaLabel={t('app.toast.region')}
      className="toaster group"
      style={
        {
          '--normal-bg': 'var(--popover)',
          '--normal-text': 'var(--popover-foreground)',
          '--normal-border': 'var(--border)',
          '--border-radius': 'var(--radius-md)',
        } as CSSProperties
      }
      {...props}
    />
  )
}

export { Toaster }
