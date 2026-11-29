import createClient from 'openapi-fetch'
import type { paths } from './schema'

/** Client unique de l'API, typé par le contrat généré (`schema.d.ts`). */
export const api = createClient<paths>({ baseUrl: '' })
