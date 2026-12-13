import { useState } from 'react'
import { useActivityLog, type AuditEntry } from '@/api/audit'
import { Button } from '@/components/ui/Button'
import { ErrorState } from '@/components/ui/ErrorState'
import { PageLoader } from '@/components/ui/Spinner'
import { card } from './styles'
import { AdminHeader, Tabs } from './ui'

type Filter = 'all' | 'company.' | 'offer.' | 'booking.' | 'payment.' | 'job.' | 'nl_query.'

const ACTION: Record<string, string> = {
  'company.approve': 'Approved company',
  'company.reject': 'Rejected company',
  'company.suspend': 'Suspended company',
  'offer.flag': 'Hid offer',
  'offer.unflag': 'Showed offer again',
  'offer.update': 'Changed offer',
  'booking.confirm': 'Confirmed booking',
  'booking.reject': 'Rejected booking',
  'booking.cancel': 'Cancelled booking',
  'payment.refund': 'Retried refund',
  'job.retry': 'Retried background job',
  'job.dismiss': 'Dismissed background job',
  'nl_query.fix': 'Fixed search SQL',
}

/** A10 · SEC-014: who did what, newest first. Read-only. */
export function ActivityPage() {
  const [filter, setFilter] = useState<Filter>('all')
  const [page, setPage] = useState(1)
  const log = useActivityLog(filter === 'all' ? undefined : filter, page)

  return (
    <>
      <AdminHeader title="Activity log" subtitle="Who changed what, and when: every admin and company action. Entries can’t be edited or deleted." />
      <div className="mt-6">
        <Tabs<Filter>
          value={filter}
          onChange={(v) => {
            setFilter(v)
            setPage(1)
          }}
          items={[
            { value: 'all', label: 'All' },
            { value: 'company.', label: 'Companies' },
            { value: 'offer.', label: 'Offers' },
            { value: 'booking.', label: 'Bookings' },
            { value: 'payment.', label: 'Refunds' },
            { value: 'nl_query.', label: 'AI fixes' },
            { value: 'job.', label: 'Background jobs' },
          ]}
        />
      </div>
      <div className={`${card} mt-5 overflow-x-auto`}>
        {log.isPending ? (
          <PageLoader />
        ) : log.isError ? (
          <ErrorState title="We couldn’t load the activity log" action={<Button onClick={() => log.refetch()}>Try again</Button>} />
        ) : log.data.data.length === 0 ? (
          <p className="p-10 text-center text-ink-2">Nothing here yet.</p>
        ) : (
          <table className="w-full min-w-[860px] text-left text-sm">
            <thead className="text-xs text-ink-3 uppercase">
              <tr className="border-b border-line">
                {['When', 'Who', 'What', 'Change'].map((h) => (
                  <th key={h} className="px-5 py-3 font-semibold tracking-wider">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {log.data.data.map((e) => (
                <tr key={e.id} className="border-b border-line align-top last:border-0">
                  <td className="px-5 py-3.5 whitespace-nowrap text-ink-2">
                    {new Date(e.created_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="font-medium">{e.actor_name ?? 'Deleted user'}</span>
                    <span className="block text-xs text-ink-3">
                      {e.actor_role}
                      {e.actor_email && ` · ${e.actor_email}`}
                    </span>
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="font-medium">{ACTION[e.action] ?? describe(e.action)}</span>
                    {e.target_type && (
                      <span className="block text-xs text-ink-3">
                        {e.target_type.replace('_', ' ')} #{e.target_id}
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-xs text-ink-2">
                    <Change entry={e} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {log.data && log.data.total > log.data.limit && (
        <div className="mt-5 flex justify-center gap-3">
          <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </Button>
          <Button variant="outline" size="sm" disabled={page * log.data.limit >= log.data.total} onClick={() => setPage((p) => p + 1)}>
            Next
          </Button>
        </div>
      )}
    </>
  )
}

/** before → after, one line per field that changed (or was set). */
function Change({ entry }: { entry: AuditEntry }) {
  const before = (entry.before ?? {}) as Record<string, unknown>
  const after = (entry.after ?? {}) as Record<string, unknown>
  const keys = [...new Set([...Object.keys(before), ...Object.keys(after)])]
  if (keys.length === 0) return <span className="text-ink-3">—</span>
  return (
    <ul className="space-y-0.5">
      {keys.map((k) => (
        <li key={k}>
          <span className="text-ink-3">{k.replaceAll('_', ' ')}: </span>
          {k in before && k in after && before[k] !== after[k] ? (
            <>
              {show(before[k])} → <span className="font-medium text-ink">{show(after[k])}</span>
            </>
          ) : (
            <span className="text-ink">{show(k in after ? after[k] : before[k])}</span>
          )}
        </li>
      ))}
    </ul>
  )
}

function show(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'string') return value.length > 80 ? `${value.slice(0, 80)}…` : value
  return String(value)
}

const VERB: Record<string, string> = { POST: 'Added', PUT: 'Changed', PATCH: 'Changed', DELETE: 'Deleted' }

/** Recorded without details (every other admin or company change): "PATCH /api/v1/admin/cities/{city_id}". */
function describe(action: string): string {
  const [method, path] = action.split(' ')
  if (!path || !(method in VERB)) return action
  return `${VERB[method]} · ${path.replace('/api/v1', '')}`
}
