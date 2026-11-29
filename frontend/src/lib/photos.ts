/* Photos from the redesign (generated in Figma as placeholders until we have licensed photography).
   Cities, hotels and places without their own image fall back to one of these. */
import abuSimbel from '@/assets/photos/abu-simbel.webp'
import alexandria from '@/assets/photos/alexandria.webp'
import aswan from '@/assets/photos/aswan.webp'
import cairo from '@/assets/photos/cairo.webp'
import dahab from '@/assets/photos/dahab.webp'
import fayoum from '@/assets/photos/fayoum.webp'
import giza from '@/assets/photos/giza.webp'
import hero from '@/assets/photos/hero.webp'
import hotel1 from '@/assets/photos/hotel-1.webp'
import hotel2 from '@/assets/photos/hotel-2.webp'
import hotel3 from '@/assets/photos/hotel-3.webp'
import hotel4 from '@/assets/photos/hotel-4.webp'
import hurghada from '@/assets/photos/hurghada.webp'
import luxor from '@/assets/photos/luxor.webp'
import museum from '@/assets/photos/museum.webp'
import nile from '@/assets/photos/nile.webp'
import philae from '@/assets/photos/philae.webp'
import scan from '@/assets/photos/scan.webp'
import sharm from '@/assets/photos/sharm.webp'
import siwa from '@/assets/photos/siwa.webp'

export const PHOTOS = { abuSimbel, alexandria, aswan, cairo, dahab, fayoum, giza, hero, hurghada, luxor, museum, nile, philae, scan, sharm, siwa }

const CITY: [RegExp, string][] = [
  [/cairo/i, cairo],
  [/giza|pyramid/i, giza],
  [/luxor|karnak|thebes/i, luxor],
  [/abu simbel/i, abuSimbel],
  [/aswan|philae|nubia/i, aswan],
  [/alex/i, alexandria],
  [/hurghada|red sea/i, hurghada],
  [/sharm/i, sharm],
  [/dahab|sinai/i, dahab],
  [/siwa/i, siwa],
  [/fayoum|faiyum/i, fayoum],
]

/** The photo for a city name such as "Cairo & Giza"; Cairo when nothing matches. */
export function cityPhoto(name?: string | null): string {
  if (!name) return cairo
  return CITY.find(([re]) => re.test(name))?.[1] ?? cairo
}

const HOTELS = [hotel1, hotel2, hotel3, hotel4]

/** A stable hotel photo for an id, so the same hotel always shows the same picture. */
export function hotelPhoto(id: number, own?: string | null): string {
  return own || HOTELS[Math.abs(id) % HOTELS.length]
}

const PLACE: [RegExp, string][] = [
  [/abu simbel/i, abuSimbel],
  [/philae/i, philae],
  [/sphinx|pyramid|giza|saqqara|djoser/i, giza],
  [/museum/i, museum],
  [/citadel|mosque|khan|islamic|coptic|church|bazaar|market/i, cairo],
  [/karnak|luxor|valley|hatshepsut|temple/i, luxor],
  [/felucca|nile|cruise/i, nile],
  [/beach|reef|dive|snorkel|bay/i, hurghada],
]

/** A photo for a place: its own image, one matching its name, or its city's photo. */
export function placePhoto(name: string, city?: string | null, own?: string | null): string {
  if (own) return own
  return PLACE.find(([re]) => re.test(name))?.[1] ?? cityPhoto(city)
}

export const HERO = hero
export const SCAN_PHOTO = scan
export const NILE_PHOTO = nile
