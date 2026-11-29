import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap, type Schemas } from './client'

export type Landing = Schemas['LandingOut']
export type ReadyTrip = Schemas['TemplateOut']
export type FeaturedOffer = Schemas['FeaturedOfferOut']

/** Ready-made trips, the offer of the week and the trust numbers for the landing page (public). */
export function useLanding() {
  return useQuery({
    queryKey: ['landing'],
    queryFn: async () => unwrap(await api.GET('/api/v1/landing')),
    staleTime: 5 * 60_000,
  })
}

/* ------------------------------------------------------------------ admin: ready-made trips */

export type TemplateIn = Schemas['TemplateIn']

export function useAdminTemplates() {
  return useQuery({
    queryKey: ['admin-templates'],
    queryFn: async () => unwrap(await api.GET('/api/v1/admin/trip-templates')),
  })
}

function useTemplateChange<T>(fn: (input: T) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-templates'] })
      void queryClient.invalidateQueries({ queryKey: ['landing'] })
    },
  })
}

export function useSaveTemplate() {
  return useTemplateChange(async ({ id, body }: { id?: number; body: Partial<TemplateIn> }) =>
    id
      ? unwrap(await api.PATCH('/api/v1/admin/trip-templates/{template_id}', { params: { path: { template_id: id } }, body }))
      : unwrap(await api.POST('/api/v1/admin/trip-templates', { body: body as TemplateIn })),
  )
}

export function useDeleteTemplate() {
  return useTemplateChange(async (id: number) =>
    unwrap(await api.DELETE('/api/v1/admin/trip-templates/{template_id}', { params: { path: { template_id: id } } })),
  )
}
