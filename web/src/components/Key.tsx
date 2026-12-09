/** One legend entry; kept on one line so a swatch never wraps away from its word. */
export function Key({ swatch, children }: { swatch: string; children: React.ReactNode }) {
  return (
    <span className="legend-key">
      <span className={`swatch ${swatch}`} /> {children}
    </span>
  )
}
