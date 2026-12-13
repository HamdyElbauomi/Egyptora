import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

/**
 * PRIV-001: Egyptora's policies. The version is the date a text last changed: when you change a text, bump its
 * version here AND in app/core/legal.py (TERMS_VERSION or BOOKING_VERSION) so signed-in users are asked again.
 * Drafts: to be reviewed by a lawyer before launch.
 */
export const TERMS_VERSION = '2026-12-13' // terms of service + privacy policy
export const BOOKING_VERSION = '2026-12-13' // booking, cancellation and refund policy
export const CONTACT_EMAIL = 'egyptora1@gmail.com'

export type LegalDoc = { title: string; version: string; intro: ReactNode; sections: { heading: string; body: ReactNode }[] }

const mail = (
  <a href={`mailto:${CONTACT_EMAIL}`} className="font-semibold text-terracotta-strong hover:underline">
    {CONTACT_EMAIL}
  </a>
)

export const PRIVACY: LegalDoc = {
  title: 'Privacy policy',
  version: TERMS_VERSION,
  intro: (
    <>
      This policy explains what Egyptora keeps about you, why, who else sees it, for how long, and how to download or delete it. Questions or requests: {mail}.
    </>
  ),
  sections: [
    {
      heading: 'Who we are',
      body: (
        <p>
          Egyptora is an AI trip planner for Egypt that connects travelers with licensed local tourism companies. Egyptora decides how your data is used and is
          responsible for it. Contact: {mail}.
        </p>
      ),
    },
    {
      heading: 'What we keep',
      body: (
        <ul>
          <li>
            <b>Your account:</b> name, email address, language, and your password stored only as a one-way hash.
          </li>
          <li>
            <b>Your trips:</b> interests, budget, number of travelers, dates, cities, the plan and your edits.
          </li>
          <li>
            <b>Messages to the trip assistant</b> and the changes it suggests.
          </li>
          <li>
            <b>Monument scans:</b> the photo and the result. We remove location (GPS) and camera details from every photo when it is uploaded.
          </li>
          <li>
            <b>Bookings:</b> guest name, phone number, note to the company, dates, room and price.
          </li>
          <li>
            <b>Payments:</b> amount, status and the payment provider’s reference. We never see or store card numbers.
          </li>
          <li>
            <b>Reviews</b> you write after a finished stay, and the <b>hotel searches</b> you type.
          </li>
          <li>
            <b>Security records:</b> your signed-in devices, the versions of our policies you accepted and when, and a record of staff actions.
          </li>
          <li>
            <b>For companies:</b> business details and the tourism licence you upload.
          </li>
        </ul>
      ),
    },
    {
      heading: 'Why we use it',
      body: (
        <ul>
          <li>To plan and save your trips, answer your questions and recognise monuments.</li>
          <li>To pass your booking request to the company you chose, take payment and send booking emails.</li>
          <li>To keep accounts safe (sign-in limits, fraud and abuse checks) and fix problems.</li>
          <li>To keep financial records that the law requires.</li>
        </ul>
      ),
    },
    {
      heading: 'Who else sees it',
      body: (
        <ul>
          <li>
            <b>The company you book with</b> sees the guest name, phone number, note, dates and room of that booking.
          </li>
          <li>
            <b>AI providers.</b> To answer the trip assistant, hotel search, place questions and monument scans, we send the text of your message, the relevant
            trip details or the photo to our AI provider (OpenRouter and the model companies it routes to; we plan to move to NVIDIA). We do not send your name
            or email address. These companies may process data outside Egypt. You can turn the AI off in Account &amp; privacy; Egyptora then answers with its
            own rules.
          </li>
          <li>
            <b>Payments</b> are handled by our payment provider (Paymob) when card payments are switched on.
          </li>
          <li>
            <b>Service providers</b> who run Egyptora for us: hosting (Amazon Web Services), email delivery, and error reports (Sentry), which receive technical
            details of errors but not your name, email address or messages.
          </li>
          <li>We do not sell your data and we do not use it for advertising.</li>
        </ul>
      ),
    },
    {
      heading: 'Cookies and storage',
      body: (
        <p>
          Egyptora uses no advertising or tracking cookies. Your browser keeps your sign-in in its local storage so you stay signed in; signing out removes it.
        </p>
      ),
    },
    {
      heading: 'How long we keep it',
      body: (
        <ul>
          <li>Your account and trips: until you delete your account. Accounts whose email was never confirmed: 30 days.</li>
          <li>Messages to the trip assistant: 1 year.</li>
          <li>Scan photos: 1 year, unless you allowed us to use the photo to improve monument recognition.</li>
          <li>Hotel searches: 90 days.</li>
          <li>Bookings and payments: 5 years, for accounting. If you delete your account they are kept without your name, phone or note.</li>
          <li>Records of staff actions: 2 years.</li>
        </ul>
      ),
    },
    {
      heading: 'Your rights',
      body: (
        <>
          <p>
            Under Egypt’s Personal Data Protection Law (Law No. 151 of 2020) you may see, download, correct and delete your data and withdraw a consent. In the
            app,{' '}
            <Link to="/account" className="font-semibold text-terracotta-strong hover:underline">
              Account &amp; privacy
            </Link>{' '}
            lets you download everything we keep about you, turn the AI off and delete your account. For anything else, write to {mail}.
          </p>
        </>
      ),
    },
    {
      heading: 'Age',
      body: <p>Egyptora is for adults. Bookings must be made by someone aged 18 or over.</p>,
    },
    {
      heading: 'Changes',
      body: <p>When this policy changes, its date changes and we ask you to accept the new version the next time you use Egyptora.</p>,
    },
  ],
}

export const TERMS: LegalDoc = {
  title: 'Terms of service',
  version: TERMS_VERSION,
  intro: <>These terms apply when you use Egyptora as a traveler or as a tourism company. By creating an account you accept them and the privacy policy.</>,
  sections: [
    {
      heading: 'What Egyptora does',
      body: (
        <p>
          Egyptora plans trips across Egypt with the help of AI and lets you request hotel stays from licensed local tourism companies. Egyptora is the platform
          between you and the company: the stay is provided by the company, under the terms shown on its offer and our booking and refund policy.
        </p>
      ),
    },
    {
      heading: 'Your account',
      body: (
        <ul>
          <li>Give your real name and an email address you can read; you need to confirm it before booking.</li>
          <li>Keep your password to yourself. You are responsible for what happens in your account.</li>
          <li>You can delete your account at any time in Account &amp; privacy.</li>
        </ul>
      ),
    },
    {
      heading: 'AI suggestions',
      body: (
        <p>
          Trip plans, answers and monument recognition are produced by AI and by rules, and can be wrong or out of date. Check opening hours, ticket prices and
          travel times before you rely on them. Prices of stays are always the company’s.
        </p>
      ),
    },
    {
      heading: 'Bookings',
      body: (
        <ul>
          <li>A booking is a request until the company confirms it. The company has 24 hours to answer; after it confirms, you have 24 hours to pay.</li>
          <li>The price and cancellation terms are fixed when you send the request.</li>
          <li>
            Cancellations and refunds follow the{' '}
            <Link to="/refunds" className="font-semibold text-terracotta-strong hover:underline">
              booking and refund policy
            </Link>
            .
          </li>
        </ul>
      ),
    },
    {
      heading: 'Tourism companies',
      body: (
        <ul>
          <li>Companies must hold a valid tourism licence and keep their offers, prices and availability accurate.</li>
          <li>Companies must answer requests on time and honour confirmed bookings. A company that cancels a paid booking refunds it in full.</li>
          <li>Egyptora may hide offers that look wrong and suspend companies that mislead travelers.</li>
        </ul>
      ),
    },
    {
      heading: 'Reviews',
      body: <p>Only travelers who finished a paid stay can review it, once. Reviews must be honest and must not contain insults or personal details.</p>,
    },
    {
      heading: 'Fair use',
      body: (
        <p>
          Don’t misuse Egyptora: no automated scraping, no attempts to break its security, no false bookings, and no content that is unlawful or abusive. We may
          limit or close accounts that do.
        </p>
      ),
    },
    {
      heading: 'Liability',
      body: (
        <p>
          Egyptora is responsible for running the platform with reasonable care. It is not responsible for the stay itself, which the company provides, or for
          losses caused by relying on AI suggestions without checking them, as far as the law allows.
        </p>
      ),
    },
    {
      heading: 'Law and contact',
      body: <p>These terms are governed by the laws of the Arab Republic of Egypt. Questions or complaints: {mail}.</p>,
    },
  ],
}

export const REFUNDS: LegalDoc = {
  title: 'Booking, cancellation and refund policy',
  version: BOOKING_VERSION,
  intro: <>What happens to your booking and your money when plans change. You accept this policy each time you request a booking.</>,
  sections: [
    {
      heading: 'Before you pay',
      body: (
        <ul>
          <li>Nothing is charged when you send a request.</li>
          <li>If the company doesn’t answer within 24 hours, or you don’t pay within 24 hours of its confirmation, the booking expires. Nothing is charged.</li>
          <li>You can cancel a request at any time before paying, at no cost.</li>
        </ul>
      ),
    },
    {
      heading: 'If you cancel a paid booking',
      body: (
        <ul>
          <li>Each offer shows whether it has free cancellation and until how many days before check-in.</li>
          <li>Within that time you get a full refund.</li>
          <li>After it, or for offers without free cancellation, the booking can be cancelled but is not refunded, unless the company agrees.</li>
          <li>Once the stay has started, contact the company.</li>
        </ul>
      ),
    },
    {
      heading: 'If the company or Egyptora cancels',
      body: (
        <p>
          If the company or the Egyptora team cancels a paid booking (for example the hotel closed), you get a full refund, whatever the offer’s cancellation
          terms, and an email with the reason.
        </p>
      ),
    },
    {
      heading: 'How refunds are paid',
      body: (
        <p>
          Refunds go back to the card or wallet you paid with, through our payment provider. How long they take to appear depends on the provider and your bank.
          If an automatic refund fails, our team refunds it by hand.
        </p>
      ),
    },
    {
      heading: 'Payments during the pilot',
      body: <p>While Egyptora runs as a pilot, card payments may be simulated and no money is taken. You will be told clearly before any real charge.</p>,
    },
    {
      heading: 'Questions',
      body: <p>Write to {mail} with your booking number.</p>,
    },
  ],
}
