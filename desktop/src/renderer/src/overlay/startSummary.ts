/** Ortak aday seçilmediğinde özette gösterilen değer. */
export const NO_PARTNER_LABEL = 'Yok'

export type SummaryRow = { label: string; value: string }

type SummaryInput = { profileName: string; partnerName: string | null; modeLabel: string }

/** Mülakat başlamadan önceki onay penceresinde gösterilen kısa özet. */
export function buildStartSummary({ profileName, partnerName, modeLabel }: SummaryInput): SummaryRow[] {
  return [
    { label: 'Ana profil', value: profileName },
    { label: 'Ortak aday', value: partnerName ?? NO_PARTNER_LABEL },
    { label: 'Ses', value: modeLabel },
  ]
}
