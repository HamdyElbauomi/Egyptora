import { useQuery } from '@tanstack/react-query'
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
