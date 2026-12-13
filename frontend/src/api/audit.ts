import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api, unwrap, type Schemas } from './client'

export type AuditEntry = Schemas['AuditEventOut']

/** SEC-014: who did what, newest first. `action` filters by prefix ("booking.", "company.suspend"). */
export function useActivityLog(action: string | undefined, page: number) {
  return useQuery({
    queryKey: ['admin-audit', action ?? 'all', page],
    queryFn: async () => unwrap(await api.GET('/api/v1/admin/audit', { params: { query: { action, page, limit: 30 } } })),
    placeholderData: keepPreviousData,
  })
}
