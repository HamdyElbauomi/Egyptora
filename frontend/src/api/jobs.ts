import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap, type Schemas } from './client'

export type FailedJob = Schemas['FailedJobOut']

/** Background jobs (emails...) that used up their retries (REL-004). */
export function useFailedJobs() {
  return useQuery({
    queryKey: ['admin-failed-jobs'],
    queryFn: async () => unwrap(await api.GET('/api/v1/admin/jobs/failed')),
  })
}

export function useJobAction() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, action }: { id: number; action: 'retry' | 'dismiss' }) => {
      const path = { params: { path: { job_id: id } } }
      if (action === 'retry') return unwrap(await api.POST('/api/v1/admin/jobs/{job_id}/retry', path))
      return unwrap(await api.POST('/api/v1/admin/jobs/{job_id}/dismiss', path))
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-failed-jobs'] })
      void queryClient.invalidateQueries({ queryKey: ['admin-stats'] })
    },
  })
}
