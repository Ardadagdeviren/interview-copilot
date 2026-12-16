import { describe, expect, it } from 'vitest'
import { buildStartSummary, NO_PARTNER_LABEL } from './startSummary'

describe('buildStartSummary', () => {
  it('lists profile, partner and audio source in order', () => {
    const rows = buildStartSummary({ profileName: 'Arda', partnerName: 'Çağrı', modeLabel: 'Mikrofon + sistem' })

    expect(rows).toEqual([
      { label: 'Ana profil', value: 'Arda' },
      { label: 'Ortak aday', value: 'Çağrı' },
      { label: 'Ses', value: 'Mikrofon + sistem' },
    ])
  })

  it('shows "Yok" when there is no partner', () => {
    const rows = buildStartSummary({ profileName: 'Arda', partnerName: null, modeLabel: 'Sadece mikrofon' })

    expect(rows[1]).toEqual({ label: 'Ortak aday', value: NO_PARTNER_LABEL })
  })
})
