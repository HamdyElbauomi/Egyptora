import { PublicFooter, PublicNav } from '@/components/layout/PublicNav'
import { formatDate } from '@/lib/format'
import type { LegalDoc } from './content'

/** PRIV-001: one policy page (privacy, terms, refunds). */
export function LegalPage({ doc }: { doc: LegalDoc }) {
  return (
    <div className="min-h-screen bg-canvas">
      <PublicNav />
      <main className="mx-auto max-w-[760px] px-4 py-12 sm:px-8 sm:py-16">
        <p className="eyebrow text-terracotta">Last updated {formatDate(doc.version, true)}</p>
        <h1 className="mt-3 font-display text-[38px] leading-tight sm:text-[48px]">{doc.title}</h1>
        <p className="mt-4 rounded-2xl border border-gold/40 bg-gold-soft px-4 py-3 text-sm text-ink-2">
          Draft: this text is waiting for a lawyer’s review before Egyptora launches.
        </p>
        <p className="mt-6 text-[17px] leading-relaxed text-ink-2">{doc.intro}</p>
        {doc.sections.map((s) => (
          <section key={s.heading} className="mt-9">
            <h2 className="text-xl font-bold">{s.heading}</h2>
            <div className="legal mt-3 space-y-3 text-[15.5px] leading-relaxed text-ink-2 [&_li]:mt-2 [&_ul]:list-disc [&_ul]:pl-5">{s.body}</div>
          </section>
        ))}
      </main>
      <PublicFooter />
    </div>
  )
}
