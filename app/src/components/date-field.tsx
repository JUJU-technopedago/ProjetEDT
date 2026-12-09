import { CalendarIcon } from 'lucide-react'
import {
  type ChangeEvent,
  type ClipboardEvent,
  type FocusEvent,
  type KeyboardEvent,
  useEffect,
  useRef,
  useState,
} from 'react'
import { flushSync } from 'react-dom'
import { Button } from '@/components/ui/button'
import { Calendar } from '@/components/ui/calendar'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { t } from '@/i18n'
import {
  type DateInputFormat,
  type Segment,
  type Segments,
  completeSegment,
  dateInputPattern,
  formatInputDate,
  invalidDateText,
  isoToSegments,
  isComplete,
  parsePastedDate,
  segmentOrder,
  segmentRange,
  segmentsToIso,
  stepSegment,
  typeDigit,
} from '@/lib/date-input'
import { cn } from '@/lib/utils'

const SEGMENT_LABEL: Record<Segment, string> = {
  day: 'app.dateField.day',
  month: 'app.dateField.month',
  year: 'app.dateField.year',
}
const SEGMENT_PLACEHOLDER: Record<Segment, string> = {
  day: 'app.dateField.dayPlaceholder',
  month: 'app.dateField.monthPlaceholder',
  year: 'app.dateField.yearPlaceholder',
}
// Taper un séparateur après un chiffre passe à la case suivante.
const SEPARATORS = new Set(['/', '-', '.', ' '])

const pad = (value: number) => String(value).padStart(2, '0')
const localDate = (iso: string) => {
  const { year, month, day } = isoToSegments(iso)
  return new Date(Number(year), Number(month) - 1, Number(day))
}
const isoOf = (date: Date) => `${String(date.getFullYear()).padStart(4, '0')}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`

/**
 * Champ de date à segments (story 2.11) : trois cases jour / mois / année rangées dans
 * l'ordre du format réglé et séparées par « / ». Les chiffres remplissent la case active
 * puis passent à la suivante ; `↑` / `↓` changent la valeur, `←` / `→` la case, `Retour
 * arrière` la vide, `Tab` sort du champ. Coller une date entière la répartit. Le bouton
 * calendrier ouvre le mois de la date saisie (sinon le mois courant).
 *
 * `value` / `onChange` : date ISO `AAAA-MM-JJ`, `''` si la saisie est incomplète, inexistante
 * ou hors de `min` / `max`. Une date mal formée ou hors bornes est signalée sous le champ ;
 * sinon `error` (refus du serveur, ou date manquante à l'envoi) s'y affiche.
 */
export function DateField({
  id,
  value,
  onChange,
  format,
  min,
  max,
  error,
  className,
  'aria-labelledby': labelledBy,
  'aria-describedby': describedBy,
}: {
  id: string
  value: string
  onChange: (value: string) => void
  format: DateInputFormat
  min?: string
  max?: string
  error?: string | null
  className?: string
  'aria-labelledby'?: string
  'aria-describedby'?: string
}) {
  const order = segmentOrder(format)
  const inRange = (iso: string) => iso !== '' && (!min || iso >= min) && (!max || iso <= max)
  const emitted = (next: Segments) => {
    const iso = segmentsToIso(next)
    return inRange(iso) ? iso : ''
  }

  const [segments, setSegments] = useState<Segments>(() => isoToSegments(value))
  // Dernières cases, lues par les gestionnaires d'événements (une frappe et le départ de la
  // case qu'elle provoque arrivent avant le rendu suivant).
  const latest = useRef(segments)
  // Valeur reçue : une valeur posée par le formulaire (« Au » qui suit « Du ») remplace les cases.
  const [received, setReceived] = useState(value)
  if (value !== received) {
    setReceived(value)
    if (value !== emitted(segments)) setSegments(isoToSegments(value))
  }
  useEffect(() => {
    latest.current = segments
  }, [segments])
  const [active, setActive] = useState(0)
  // Le champ a été quitté : une saisie partielle y est alors signalée.
  const [left, setLeft] = useState(false)
  const [open, setOpen] = useState(false)
  // Mois ouvert sans date saisie : le mois courant au moment de l'ouverture, ramené entre
  // `min` et `max`.
  const [opening, setOpening] = useState('')
  const typing = useRef(false)
  const refs = useRef<(HTMLInputElement | null)[]>([])
  const container = useRef<HTMLDivElement>(null)

  function commit(next: Segments) {
    latest.current = next
    setSegments(next)
    const iso = emitted(next)
    setReceived(iso)
    if (iso !== value) onChange(iso)
  }

  function focusSegment(index: number) {
    const target = Math.max(0, Math.min(order.length - 1, index))
    typing.current = false
    setActive(target)
    refs.current[target]?.focus()
  }

  /** Case quittée : un chiffre seul est complété (« 4 » → « 04 »). */
  function settle(segment: Segment) {
    const current = latest.current
    const completed = completeSegment(current[segment], segment)
    if (completed !== current[segment]) commit({ ...current, [segment]: completed })
  }

  /** Chiffres tapés à partir de la case `index` : chaque case complète passe à la suivante. */
  function typeDigits(index: number, digits: string) {
    let at = index
    for (const digit of digits) {
      const segment = order[at]
      const current = latest.current
      const { value: typed, advance } = typeDigit(current[segment], digit, segment, typing.current)
      commit({ ...current, [segment]: typed })
      if (advance && at < order.length - 1) {
        at += 1
        typing.current = false
      } else typing.current = !advance
    }
    if (at !== index) {
      const keepTyping = typing.current
      focusSegment(at)
      typing.current = keepTyping
    }
  }

  /**
   * Clavier virtuel (tablette, téléphone) : ses touches arrivent souvent sans `key` utile
   * (`Unidentified`) et modifient le texte de la case ; les chiffres ajoutés sont rejoués
   * comme au clavier physique, un effacement vide la case. La case reste contrôlée.
   */
  function handleInput(event: ChangeEvent<HTMLInputElement>, index: number) {
    const segment = order[index]
    const before = latest.current[segment]
    const after = event.target.value
    const data = (event.nativeEvent as InputEvent).data
    const digits = (data ?? (after.length > before.length ? after.slice(before.length) : '')).replace(/\D/g, '')
    if (digits) typeDigits(index, digits)
    else if (after.length < before.length) {
      typing.current = false
      commit({ ...latest.current, [segment]: '' })
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>, index: number) {
    const segment = order[index]
    const segments = latest.current
    const key = event.key
    if (event.ctrlKey || event.metaKey || event.altKey) return
    if (/^\d$/.test(key)) {
      event.preventDefault()
      typeDigits(index, key)
      return
    }
    if (key === 'Enter') {
      // Comme un champ natif : Entrée envoie le formulaire, la case quittée d'abord complétée.
      event.preventDefault()
      flushSync(() => settle(segment))
      event.currentTarget.form?.requestSubmit()
      return
    }
    if (SEPARATORS.has(key)) {
      event.preventDefault()
      // Seulement en cours de frappe : « 1/3/2027 » ; après un saut de case automatique
      // (« 10/ »), le séparateur est déjà franchi.
      if (typing.current && index < order.length - 1) {
        settle(segment)
        focusSegment(index + 1)
      }
      return
    }
    switch (key) {
      case 'ArrowUp':
      case 'ArrowDown': {
        event.preventDefault()
        typing.current = false
        const delta = key === 'ArrowUp' ? 1 : -1
        commit({ ...segments, [segment]: stepSegment(segments, segment, delta, new Date().getFullYear()) })
        return
      }
      case 'ArrowLeft':
      case 'ArrowRight':
        event.preventDefault()
        settle(segment)
        focusSegment(index + (key === 'ArrowRight' ? 1 : -1))
        return
      case 'Backspace':
      case 'Delete':
        event.preventDefault()
        typing.current = false
        commit({ ...segments, [segment]: '' })
        return
      default:
    }
  }

  function handlePaste(event: ClipboardEvent<HTMLElement>) {
    event.preventDefault()
    const pasted = parsePastedDate(event.clipboardData.getData('text'), format)
    if (pasted) commit(pasted)
  }

  function handleBlur(event: FocusEvent<HTMLDivElement>) {
    if (open || container.current?.contains(event.relatedTarget as Node | null)) return
    setLeft(true)
  }

  const iso = segmentsToIso(segments)
  const empty = order.every((segment) => segments[segment] === '')
  let ownError: string | null = null
  if (iso !== '' && !inRange(iso)) {
    ownError = t('app.dateField.outOfRange', {
      min: min ? formatInputDate(min, format) : '…',
      max: max ? formatInputDate(max, format) : '…',
    })
  } else if (iso === '' && (isComplete(segments) || (left && !empty))) {
    ownError = invalidDateText(format)
  }
  // L'erreur de saisie prime : elle dit précisément ce qui ne va pas dans les cases.
  const shownError = ownError || error
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedByIds = [describedBy, hintId, shownError ? errorId : null].filter(Boolean).join(' ')
  const selected = iso !== '' ? localDate(iso) : undefined

  return (
    <div className={cn('flex flex-col gap-1', className)}>
      <div
        ref={container}
        onBlur={handleBlur}
        onFocus={() => setLeft(false)}
        className={cn(
          'flex h-9 w-fit items-center gap-1 rounded-md border bg-background pl-3 shadow-xs focus-within:border-ring focus-within:ring-[3px] focus-within:ring-ring',
          shownError && 'border-destructive',
        )}
      >
        <div
          id={id}
          role="group"
          aria-labelledby={labelledBy}
          aria-describedby={describedByIds}
          aria-invalid={shownError ? true : undefined}
          className="flex items-center tabular-nums"
          onPaste={handlePaste}
        >
          {order.map((segment, index) => {
            const text = segments[segment]
            const placeholder = t(SEGMENT_PLACEHOLDER[segment])
            const { min: lowest, max: highest } = segmentRange(segment, segments)
            return (
              <span key={segment} className="flex items-center">
                {index > 0 && (
                  <span aria-hidden="true" className="px-0.5 text-muted-foreground">
                    /
                  </span>
                )}
                <input
                  ref={(element) => {
                    refs.current[index] = element
                  }}
                  type="text"
                  role="spinbutton"
                  tabIndex={index === active ? 0 : -1}
                  value={text}
                  placeholder={placeholder}
                  size={placeholder.length}
                  autoComplete="off"
                  aria-label={t(SEGMENT_LABEL[segment])}
                  aria-invalid={shownError ? true : undefined}
                  aria-valuenow={text === '' ? undefined : Number(text)}
                  aria-valuetext={text === '' ? t('app.dateField.empty') : String(Number(text))}
                  aria-valuemin={lowest}
                  aria-valuemax={highest}
                  inputMode="numeric"
                  className={cn(
                    'rounded-sm border-0 bg-transparent px-0.5 text-center caret-transparent outline-none placeholder:text-muted-foreground focus:bg-accent focus:text-accent-foreground',
                    segment === 'year' ? 'w-[calc(4ch+0.25rem)]' : 'w-[calc(2ch+0.25rem)]',
                  )}
                  onFocus={() => {
                    typing.current = false
                    setActive(index)
                  }}
                  onBlur={() => settle(segment)}
                  onKeyDown={(event) => handleKeyDown(event, index)}
                  onChange={(event) => handleInput(event, index)}
                />
              </span>
            )
          })}
        </div>
        <Popover
          open={open}
          onOpenChange={(next) => {
            if (next) {
              const today = isoOf(new Date())
              setOpening(min && today < min ? min : max && today > max ? max : today)
            }
            setOpen(next)
          }}
        >
          <PopoverTrigger asChild>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="size-8"
              // « Choisir dans le calendrier » suivi du libellé du champ (« Du », « Au »).
              aria-labelledby={[`${id}-calendar`, labelledBy].filter(Boolean).join(' ')}
            >
              <CalendarIcon aria-hidden="true" />
              <span id={`${id}-calendar`} className="sr-only">
                {t('app.dateField.calendar')}
              </span>
            </Button>
          </PopoverTrigger>
          <PopoverContent align="end" className="w-auto p-2">
            <Calendar
              mode="single"
              autoFocus
              selected={selected}
              defaultMonth={selected ?? (opening ? localDate(opening) : undefined)}
              startMonth={min ? localDate(min) : undefined}
              endMonth={max ? localDate(max) : undefined}
              disabled={[...(min ? [{ before: localDate(min) }] : []), ...(max ? [{ after: localDate(max) }] : [])]}
              onSelect={(date) => {
                if (date) commit(isoToSegments(isoOf(date)))
                setOpen(false)
              }}
            />
          </PopoverContent>
        </Popover>
      </div>
      <p id={hintId} className="typo-label text-muted-foreground">
        {dateInputPattern(format)}
      </p>
      {shownError && (
        <p id={errorId} role="alert" className="typo-label text-destructive">
          {shownError}
        </p>
      )}
    </div>
  )
}
