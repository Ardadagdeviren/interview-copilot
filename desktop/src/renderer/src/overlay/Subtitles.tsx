import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { isNearBottom } from './scroll'
import type { Utterance } from './sessionReducer'

function addresseeBadge(item: Utterance, partnerName: string): string | null {
  if (item.speaker !== 'interviewer') return null
  switch (item.addressee) {
    case 'me':
      return '→ Sana'
    case 'partner':
      return `→ ${partnerName}`
    case 'both':
      return '→ İkinize'
    default:
      return null
  }
}

function SubtitleLine({ item, partnerName }: { item: Utterance; partnerName: string | null }) {
  const isPartner = item.speaker === 'partner'
  const badge = isPartner ? partnerName : partnerName && addresseeBadge(item, partnerName)
  const classes = ['subtitle', item.isFinal ? '' : 'subtitle--interim', isPartner ? 'subtitle--partner' : '']
  return (
    <div className={classes.filter(Boolean).join(' ')}>
      <p className="subtitle__original">
        {badge && <span className={`subtitle__badge${isPartner ? ' subtitle__badge--partner' : ''}`}>{badge}</span>}
        {item.text}
      </p>
      {item.translation && !isPartner && <p className="subtitle__translation">{item.translation}</p>}
    </div>
  )
}

/**
 * Karşı tarafın konuşmalarını ve çevirilerini gösterir. Kullanıcı yukarı
 * kaydırıp eski satırları okurken yeni satırlar onu en alta çekmez.
 */
export function Subtitles({ utterances, partnerName }: { utterances: readonly Utterance[]; partnerName: string | null }) {
  const containerRef = useRef<HTMLElement>(null)
  const [isFollowing, setIsFollowing] = useState(true)
  const visible = utterances.filter((item) => item.role === 'them')

  const scrollToBottom = (): void => {
    const container = containerRef.current
    if (container) container.scrollTop = container.scrollHeight
  }

  useLayoutEffect(() => {
    if (isFollowing) scrollToBottom()
  }, [utterances, isFollowing])

  // Yeni mülakatta liste boşalınca takip kendiliğinden yeniden başlar.
  useEffect(() => {
    if (visible.length === 0) setIsFollowing(true)
  }, [visible.length])

  const handleScroll = (): void => {
    const container = containerRef.current
    if (container) setIsFollowing(isNearBottom(container))
  }

  return (
    <section ref={containerRef} className="panel subtitles" aria-label="Canlı çeviri" onScroll={handleScroll}>
      {visible.length === 0 && <p className="placeholder">Karşı taraf konuşunca çeviri burada görünür.</p>}
      {visible.map((item) => (
        <SubtitleLine key={item.id} item={item} partnerName={partnerName} />
      ))}
      {!isFollowing && (
        <button type="button" className="button subtitles__jump" onClick={() => setIsFollowing(true)}>
          ↓ En sona git
        </button>
      )}
    </section>
  )
}
