/** Shown on legal pages until they have been reviewed by a lawyer. */
export function LegalDraftNotice() {
  return (
    <div role="note" className="max-w-[68ch] border-l-2 border-accent bg-accent-wash/50 px-5 py-4 text-[15px] leading-relaxed text-ink">
      <strong className="font-medium">Draft pending legal review.</strong> This page describes how the service actually works today, but it has not yet been reviewed by a lawyer and the legal entity operating ArchNova has not yet been named. It will be replaced before public launch.
    </div>
  );
}
