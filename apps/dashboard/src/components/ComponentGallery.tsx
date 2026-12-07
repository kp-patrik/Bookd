import { useState } from 'react';

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'destructive';

function Button({ children, variant = 'primary', loading = false }: { children: string; variant?: ButtonVariant; loading?: boolean }) {
  const styles: Record<ButtonVariant, string> = {
    primary: 'bg-[var(--primary)] text-white',
    secondary: 'bg-[var(--surface-3)] text-[var(--text-primary)]',
    ghost: 'bg-transparent text-[var(--text-secondary)]',
    destructive: 'bg-[var(--danger)] text-white',
  };
  return <button className={`min-h-12 rounded-2xl px-4 font-semibold transition hover:brightness-110 ${styles[variant]}`}>{loading ? 'Loading…' : children}</button>;
}

function Chip({ children, selected = false }: { children: string; selected?: boolean }) {
  return <button className={`min-h-12 rounded-xl border px-4 text-sm font-semibold ${selected ? 'border-[var(--primary)] bg-[var(--primary-soft)] text-[var(--text-primary)]' : 'border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-secondary)]'}`}>{children}</button>;
}

function ComponentGallery() {
  const [selected, setSelected] = useState('Today');
  return (
    <main className="min-h-screen bg-[var(--bg)] p-6 text-[var(--text-primary)]">
      <div className="mx-auto max-w-6xl">
        <header className="mb-8">
          <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[var(--primary)]">Bookd components</p>
          <h1 className="mt-2 text-3xl font-semibold">Dark-first component gallery</h1>
          <p className="mt-2 max-w-2xl text-[var(--text-secondary)]">Every component uses semantic theme tokens, 48px minimum tap targets, restrained borders, and accessible text contrast.</p>
        </header>

        <div className="grid gap-6 md:grid-cols-2">
          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface-1)] p-5">
            <h2 className="mb-4 text-lg font-semibold">Button</h2>
            <div className="flex flex-wrap gap-3">
              <Button>Primary</Button><Button variant="secondary">Secondary</Button><Button variant="ghost">Ghost</Button><Button variant="destructive">Destructive</Button><Button loading>Loading</Button>
            </div>
          </section>

          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface-1)] p-5">
            <h2 className="mb-4 text-lg font-semibold">Input, search and OTP</h2>
            <div className="space-y-3">
              <input aria-label="Search" placeholder="Search businesses" className="min-h-12 w-full rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-4 text-[var(--text-primary)] outline-none focus:border-[var(--primary)]" />
              <div className="flex gap-2">{[1, 2, 3, 4, 5, 6].map((digit) => <input key={digit} aria-label={`OTP digit ${digit}`} maxLength={1} className="h-12 w-12 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] text-center text-lg" />)}</div>
              <p className="text-xs text-[var(--danger)]">Inline validation appears here without shifting the layout.</p>
            </div>
          </section>

          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface-1)] p-5">
            <h2 className="mb-4 text-lg font-semibold">Chips and segmented control</h2>
            <div className="flex flex-wrap gap-2">{['Today', 'Tomorrow', 'This week'].map((label) => <span key={label} onClick={() => setSelected(label)}><Chip selected={selected === label}>{label}</Chip></span>)}</div>
          </section>

          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface-1)] p-5">
            <h2 className="mb-4 text-lg font-semibold">Business card and service row</h2>
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface-2)] p-4">
              <div className="flex items-center gap-3"><div className="grid h-12 w-12 place-items-center rounded-full bg-[var(--primary-soft)] font-semibold text-[var(--primary)]">SS</div><div><p className="font-semibold">Solstice Studio</p><p className="text-sm text-[var(--text-secondary)]">4.9 ★ · 0.8 mi away</p></div><span className="ml-auto rounded-xl bg-[var(--primary-soft)] px-3 py-2 text-xs font-semibold text-[var(--perk)]">10% off</span></div>
              <div className="mt-4 flex items-center justify-between border-t border-[var(--border)] pt-4"><span><strong>Deep massage</strong><small className="ml-2 text-[var(--text-secondary)]">45 min</small></span><strong className="tabular-nums">$89</strong></div>
            </div>
          </section>

          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface-1)] p-5">
            <h2 className="mb-4 text-lg font-semibold">Calendar strip and time-slot grid</h2>
            <div className="grid grid-cols-4 gap-2">{['Mon 12', 'Tue 13', 'Wed 14', 'Thu 15'].map((day, index) => <Chip key={day} selected={index === 1}>{day}</Chip>)}</div>
            <div className="mt-3 grid grid-cols-3 gap-2">{['2:30 PM', '4:00 PM', '6:15 PM'].map((time) => <Chip key={time}>{time}</Chip>)}</div>
          </section>

          <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface-1)] p-5">
            <h2 className="mb-4 text-lg font-semibold">States and feedback</h2>
            <div className="space-y-3">
              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-4"><span className="text-[var(--text-secondary)]">Skeleton loader · ▬▬▬▬▬</span></div>
              <div className="rounded-xl border border-[var(--primary)] bg-[var(--primary-soft)] p-4">Toast: Booking saved</div>
              <div className="rounded-xl border border-[var(--border)] p-4 text-[var(--text-secondary)]">Empty state: No bookings yet · <Button variant="secondary">Explore services</Button></div>
              <div className="rounded-xl border border-[var(--danger)]/40 bg-[var(--surface-2)] p-4 text-[var(--danger)]">Error state: We could not load bookings. Try again.</div>
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}

export { ComponentGallery };
