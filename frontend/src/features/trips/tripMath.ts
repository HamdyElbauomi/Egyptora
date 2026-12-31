import type { TripDay, TripItem } from '@/api/queries'
import type { IconName } from '@/components/ui/Icon'

/** "09:00:00" → minutes after midnight */
export function minutes(time: string | null | undefined): number | null {
  if (!time) return null
  const [h, m] = time.split(':').map(Number)
  return h * 60 + m
}

/** 45 → "45 min", 90 → "1.5 h", 180 → "3 h" */
export function formatDuration(total: number): string {
  if (total < 60) return `${total} min`
  const hours = Math.round((total / 60) * 2) / 2
  return `${hours} h`
}

export function itemDuration(item: TripItem): string | null {
  const start = minutes(item.start_time)
  const end = minutes(item.end_time)
  return start !== null && end !== null && end > start ? formatDuration(end - start) : null
}

/** Free minutes between one stop's end and the next stop's start. */
export function gapAfter(item: TripItem, next: TripItem | undefined): number | null {
  const end = minutes(item.end_time)
  const start = minutes(next?.start_time)
  return end !== null && start !== null && start > end ? start - end : null
}

export interface CostBreakdown {
  hotels: number
  nights: number
  tickets: number
  other: number
  total: number
}

/** Per-person costs (BL-004): each traveler's share of the rooms (rooms of two), plus their own tickets.
    `total` is the trip's per-person figure; what's left over is food, transport and extras. */
export function costBreakdown(itinerary: TripDay[], total: number, travelers = 1, rooms = 1): CostBreakdown {
  let hotels = 0
  let nights = 0
  let tickets = 0
  for (const day of itinerary) {
    if (day.hotel) {
      hotels += day.hotel.price_per_night
      nights += 1
    }
    for (const item of day.items) tickets += item.cost
  }
  const share = Math.ceil((hotels * rooms) / Math.max(1, travelers))
  return { hotels: share, nights, tickets, other: Math.max(0, total - share - tickets), total }
}

/** "Cairo → Luxor" in visiting order, one entry per stay. */
export function route(itinerary: TripDay[]): string {
  const names: string[] = []
  for (const day of itinerary) if (names[names.length - 1] !== day.city_name) names.push(day.city_name)
  return names.join(' → ')
}


export const TYPE_LABEL: Record<string, string> = { visit: 'Visit', meal: 'Meal', transport: 'Travel', free_time: 'Free time' }

export const TYPE_ICON: Record<string, IconName> = { visit: 'history', meal: 'food', transport: 'train', free_time: 'leaf' }

export function itemTitle(item: TripItem): string {
  return item.place_name ?? item.note ?? TYPE_LABEL[item.type] ?? 'Stop'
}

/** Stops with no price in the plan (lunch, drives, places whose ticket price we don't have): not free, just not counted. */
export function hasUnpriced(itinerary: TripDay[]): boolean {
  return itinerary.some((d) => d.items.some((i) => !i.cost && i.type !== 'free_time'))
}

/** What the notes under a trip's total say when some stops have no price. */
export const UNPRICED_NOTE = 'Lunches, travel and tickets shown without a price are not in the total.'

/** Places to see on a day; lunch and drives aren't stops. */
export function stopCount(day: TripDay): number {
  return day.items.filter((i) => i.place_id || i.type === 'visit').length
}

/** The nights in a row in the same hotel as `day`'s night (one check-in, one check-out). */
export function sameHotelNights(itinerary: TripDay[], day: TripDay): TripDay[] {
  const same = (d?: TripDay) => d?.hotel?.hotel_id === day.hotel?.hotel_id && d?.city_id === day.city_id
  let start = itinerary.findIndex((d) => d.id === day.id)
  let end = start
  while (start > 0 && same(itinerary[start - 1])) start--
  while (end < itinerary.length - 1 && same(itinerary[end + 1])) end++
  return itinerary.slice(start, end + 1)
}

const BOARD: Record<string, string> = { room_only: 'Room only', breakfast: 'Breakfast', half_board: 'Half board', all_inclusive: 'All inclusive' }

/** "Double", "Breakfast", "Free cancellation"… what the chosen offer includes. */
export function hotelIncludes(hotel: NonNullable<TripDay['hotel']>): string[] {
  return [
    hotel.room_type,
    BOARD[hotel.board] ?? (hotel.breakfast_included ? 'Breakfast' : null),
    hotel.free_cancellation && 'Free cancellation',
    hotel.airport_pickup && 'Airport pickup',
  ].filter((x): x is string => Boolean(x))
}

/** The nights in a row spent in the same city as `day` (the stay this night belongs to). */
export function stayOf(itinerary: TripDay[], day: TripDay): TripDay[] {
  const days = itinerary
  let start = days.findIndex((d) => d.id === day.id)
  let end = start
  while (start > 0 && days[start - 1].city_id === day.city_id) start--
  while (end < days.length - 1 && days[end + 1].city_id === day.city_id) end++
  return days.slice(start, end + 1)
}
