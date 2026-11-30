import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

/** Bloc de chargement, décoratif : l'état est annoncé ailleurs, en texte. */
function Skeleton({ className, ...props }: ComponentProps<'div'>) {
  return (
    <div
      data-slot="skeleton"
      aria-hidden="true"
      className={cn('animate-pulse rounded-md bg-accent', className)}
      {...props}
    />
  )
}

export { Skeleton }
