import { useEffect, useState } from 'react'
import { DEFAULT_MIC_ID, resolveMicId } from '../audio/microphones'
import { MODE_SOURCES, type Mode, type SessionRole } from '../ws/protocol'
import { AnswerPanel, type AnswerToggle } from './AnswerPanel'
import { AudioTestButton, AudioTestMeters } from './AudioTest'
import { useGenerateAnswerKey } from './answerShortcut'
import { SourceIndicator } from './SourceIndicator'
import { StartConfirm } from './StartConfirm'
import { buildStartSummary } from './startSummary'
import { Subtitles } from './Subtitles'
import { useAnswerLevel } from './useAnswerLevel'
import { useAudioTest } from './useAudioTest'
import { useInterview } from './useInterview'
import { useMicrophones } from '../audio/useMicrophones'
import { readStoredId, storeId } from './storedChoice'
import { useProfiles } from './useBackendList'
import type { StartTarget } from './useInterview'
import { useRoleSetup } from './useRoleSetup'
import { useStoredToggle } from './useStoredToggle'

const MODE_STORAGE_KEY = 'copilot.mode'
const PROFILE_STORAGE_KEY = 'copilot.profileId'
const MIC_STORAGE_KEY = 'copilot.micId'
const AUTO_ANSWER_STORAGE_KEY = 'copilot.autoAnswer'
const NATURAL_SPEECH_STORAGE_KEY = 'copilot.naturalSpeech'
const PARTNER_STORAGE_KEY = 'copilot.partnerId'
const NO_CHOICE = ''
const ROLE_LABELS: Record<SessionRole, string> = {
  candidate: 'Rol: Aday',
  interviewer: 'Rol: Mülakatçı',
}
const MODE_LABELS: Record<Mode, string> = {
  dual: 'Mikrofon + sistem',
  mic: 'Sadece mikrofon',
  system: 'Sadece sistem sesi',
}

function readStoredMode(): Mode {
  const stored = localStorage.getItem(MODE_STORAGE_KEY)
  return stored !== null && stored in MODE_LABELS ? (stored as Mode) : 'dual'
}

export function Overlay() {
  const interview = useInterview()
  const { state } = interview
  const isBackendReady = state.connection === 'open'
  const { items: profiles, error: profilesError } = useProfiles(isBackendReady)
  const roleSetup = useRoleSetup(isBackendReady, profiles)
  const answerLevel = useAnswerLevel(isBackendReady)
  const [mode, setMode] = useState<Mode>(readStoredMode)
  const [storedProfileId, setStoredProfileId] = useState<number | null>(() => readStoredId(PROFILE_STORAGE_KEY))
  const [storedPartnerId, setStoredPartnerId] = useState<number | null>(() => readStoredId(PARTNER_STORAGE_KEY))
  const [isAutoAnswer, setIsAutoAnswer] = useStoredToggle(AUTO_ANSWER_STORAGE_KEY)
  const [isNaturalSpeech, setIsNaturalSpeech] = useStoredToggle(NATURAL_SPEECH_STORAGE_KEY)
  const microphones = useMicrophones()
  const [storedMicId, setStoredMicId] = useState<string | null>(() => localStorage.getItem(MIC_STORAGE_KEY))
  const micId = resolveMicId(storedMicId, microphones)
  const usesMic = MODE_SOURCES[mode].includes('mic')
  const [isAudioTesting, setIsAudioTesting] = useState(false)
  const [isConfirmingStart, setIsConfirmingStart] = useState(false)

  const isLive = state.phase === 'live'
  const role = isLive ? state.role : roleSetup.role
  const isInterviewerRole = role === 'interviewer'
  const audioLevels = useAudioTest((isAudioTesting || isConfirmingStart) && state.phase === 'idle', MODE_SOURCES[mode], micId)
  const selectedProfile = profiles.find((profile) => profile.id === storedProfileId) ?? profiles[0]
  const selectedProfileId = selectedProfile?.id ?? null
  const partnerOptions = profiles.filter((profile) => profile.id !== selectedProfileId)
  const partnerId = partnerOptions.some((profile) => profile.id === storedPartnerId) ? storedPartnerId : null

  useEffect(() => {
    document.body.classList.toggle('is-live', isLive)
  }, [isLive])

  const { generateAnswer } = interview
  useGenerateAnswerKey(isLive, generateAnswer)

  const chooseProfile = (profileId: number): void => {
    setStoredProfileId(profileId)
    localStorage.setItem(PROFILE_STORAGE_KEY, String(profileId))
    if (isLive) interview.setProfile(profileId)
  }

  const choosePartner = (value: string): void => {
    const next = value === NO_CHOICE ? null : Number(value)
    setStoredPartnerId(next)
    storeId(PARTNER_STORAGE_KEY, next)
  }

  const chooseCandidateCv = (value: string): void => {
    roleSetup.chooseCandidateCv(value === NO_CHOICE ? null : Number(value))
  }

  const startTarget = (): StartTarget | null => {
    if (!isInterviewerRole) {
      return selectedProfileId === null ? null : { role: 'candidate', profileId: selectedProfileId }
    }
    const { interviewer, candidateCvId } = roleSetup
    return interviewer ? { role: 'interviewer', interviewerId: interviewer.id, candidateProfileId: candidateCvId } : null
  }
  const target = startTarget()

  const chooseMic = (next: string): void => {
    setStoredMicId(next)
    localStorage.setItem(MIC_STORAGE_KEY, next)
  }

  const answerToggles: AnswerToggle[] = [
    {
      label: 'Otomatik cevap',
      title: 'Açıkken mülakatçının sorusu bitince cevap kendiliğinden üretilir',
      isOn: isAutoAnswer,
      onToggle: () => {
        setIsAutoAnswer(!isAutoAnswer)
        if (isLive) interview.setAutoAnswer(!isAutoAnswer)
      },
    },
    {
      label: 'Doğal konuşma',
      title: 'Açıkken cevaplara "um, well" gibi dolgu sözcükleri, duraklamalar ve küçük düzeltmeler eklenir',
      isOn: isNaturalSpeech,
      onToggle: () => {
        setIsNaturalSpeech(!isNaturalSpeech)
        if (isLive) interview.setNaturalSpeech(!isNaturalSpeech)
      },
    },
  ]

  const startInterview = (): void => {
    if (target === null) return
    setIsAudioTesting(false)
    setIsConfirmingStart(false)
    void interview.start(target, mode, micId, {
      autoAnswer: isAutoAnswer,
      naturalSpeech: isNaturalSpeech,
      partnerProfileId: partnerId,
    })
  }

  // Aday rolünde önce kısa bir son kontrol penceresi açılır; mülakatçı rolünde doğrudan başlar.
  const requestStart = (): void => {
    if (target === null) return
    if (isInterviewerRole) startInterview()
    else setIsConfirmingStart(true)
  }

  const partnerName = partnerOptions.find((profile) => profile.id === partnerId)?.name ?? null
  const startSummary = buildStartSummary({
    profileName: selectedProfile?.name ?? '',
    partnerName,
    modeLabel: MODE_LABELS[mode],
  })

  const chooseMode = (next: Mode): void => {
    setMode(next)
    localStorage.setItem(MODE_STORAGE_KEY, next)
  }

  // Canlı mülakatta pencere kapanmadan önce ana süreç onay sorar (will-prevent-unload).
  useEffect(() => {
    if (!isLive) return
    const handleBeforeUnload = (event: BeforeUnloadEvent): void => {
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)
    return () => window.removeEventListener('beforeunload', handleBeforeUnload)
  }, [isLive])

  const listError = isInterviewerRole ? (roleSetup.error ?? profilesError) : profilesError
  const notice = !isBackendReady ? 'Backend\'e bağlanılıyor…' : (state.notice ?? listError)

  return (
    <div className="overlay">
      <header className="panel header">
        <SourceIndicator sources={state.sources} />
        <div className="header__actions">
          <button
            type="button"
            className="button"
            title="Profiller, deneme mülakatı ve ayarlar"
            onClick={() => void window.copilot.showMain()}
          >
            Ana sayfa
          </button>
          <button
            type="button"
            className="button button--quit"
            aria-label="Copilot penceresini kapat"
            title="Copilot penceresini kapat"
            onClick={() => window.close()}
          >
            ✕
          </button>
        </div>
      </header>

      {notice && (
        <div className="panel notice" role="status">
          <span>{notice}</span>
          <span className="header__actions">
            {state.noticeAction === 'screen-settings' && (
              <button type="button" className="button" onClick={() => void window.copilot.openScreenSettings()}>
                Ayarları aç
              </button>
            )}
            {state.notice && (
              <button type="button" className="button" onClick={interview.dismissNotice}>
                Tamam
              </button>
            )}
          </span>
        </div>
      )}

      <Subtitles utterances={state.utterances} partnerName={state.partnerName} />
      <AnswerPanel
        answer={state.answer}
        history={state.answerHistory}
        isLive={isLive}
        role={role}
        isAutoAnswer={isAutoAnswer}
        toggles={answerToggles}
        answerLevel={answerLevel}
        onGenerate={generateAnswer}
      />

      <footer className="panel setup">
        {!isLive && (
          <div className="footer">
            <select aria-label="Ses kaynağı" value={mode} onChange={(event) => chooseMode(event.target.value as Mode)}>
              {(Object.keys(MODE_LABELS) as Mode[]).map((key) => (
                <option key={key} value={key}>
                  {MODE_LABELS[key]}
                </option>
              ))}
            </select>
            {usesMic && (
              <select aria-label="Mikrofon" value={micId} onChange={(event) => chooseMic(event.target.value)}>
                <option value={DEFAULT_MIC_ID}>Varsayılan mikrofon</option>
                {microphones.map((microphone) => (
                  <option key={microphone.id} value={microphone.id}>
                    {microphone.label}
                  </option>
                ))}
              </select>
            )}
            <AudioTestButton isActive={isAudioTesting} onToggle={() => setIsAudioTesting(!isAudioTesting)} />
          </div>
        )}
        {!isLive && (
          <div className="footer">
            <select
              aria-label="Rol"
              title="Aday: cevap önerisi alırsın. Mülakatçı: karşındaki adaya okuyacağın cümleler gelir."
              value={roleSetup.role}
              onChange={(event) => roleSetup.chooseRole(event.target.value as SessionRole)}
            >
              {(Object.keys(ROLE_LABELS) as SessionRole[]).map((key) => (
                <option key={key} value={key}>
                  {ROLE_LABELS[key]}
                </option>
              ))}
            </select>
            {isInterviewerRole ? (
              <select
                aria-label="Adayın CV'si"
                title="Mülakatçı adayın CV'sini önceden okumuş gibi davranır"
                value={roleSetup.candidateCvId ?? NO_CHOICE}
                onChange={(event) => chooseCandidateCv(event.target.value)}
              >
                <option value={NO_CHOICE}>Adayın CV'si yok</option>
                {profiles.map((profile) => (
                  <option key={profile.id} value={profile.id}>
                    Aday CV: {profile.name}
                  </option>
                ))}
              </select>
            ) : (
              <select
                aria-label="Ortak aday"
                title="Aynı mülakatta seninle birlikte görüşülen kişinin profili"
                value={partnerId ?? NO_CHOICE}
                disabled={partnerOptions.length === 0}
                onChange={(event) => choosePartner(event.target.value)}
              >
                <option value={NO_CHOICE}>Ortak aday yok</option>
                {partnerOptions.map((profile) => (
                  <option key={profile.id} value={profile.id}>
                    Ortak aday: {profile.name}
                  </option>
                ))}
              </select>
            )}
          </div>
        )}
        {!isLive && isAudioTesting && !isConfirmingStart && <AudioTestMeters sources={MODE_SOURCES[mode]} levels={audioLevels} />}
        <div className="footer">
          {isInterviewerRole ? (
            <select
              aria-label="Mülakatçı"
              title={roleSetup.interviewer?.name}
              value={roleSetup.interviewer?.id ?? NO_CHOICE}
              disabled={isLive || roleSetup.interviewers.length === 0}
              onChange={(event) => roleSetup.chooseInterviewer(Number(event.target.value))}
            >
              {roleSetup.interviewers.length === 0 && (
                <option value={NO_CHOICE}>Önce Deneme'den mülakatçı oluştur</option>
              )}
              {roleSetup.interviewers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          ) : (
            <select
              aria-label="Profil"
              title={selectedProfile?.name}
              value={selectedProfileId ?? ''}
              disabled={profiles.length === 0}
              onChange={(event) => chooseProfile(Number(event.target.value))}
            >
              {profiles.length === 0 && <option value="">Önce profil oluştur</option>}
              {profiles.map((profile) => (
                <option key={profile.id} value={profile.id}>
                  {profile.name}
                </option>
              ))}
            </select>
          )}
          {isLive ? (
            <button type="button" className="button button--danger" onClick={interview.stop}>
              Bitir
            </button>
          ) : (
            <button
              type="button"
              className="button button--primary"
              disabled={!isBackendReady || target === null || state.phase === 'starting'}
              onClick={requestStart}
            >
              {state.phase === 'starting' ? 'Başlatılıyor…' : 'Mülakatı başlat'}
            </button>
          )}
        </div>
      </footer>

      {isConfirmingStart && !isLive && (
        <StartConfirm
          rows={startSummary}
          sources={MODE_SOURCES[mode]}
          levels={audioLevels}
          onConfirm={startInterview}
          onCancel={() => setIsConfirmingStart(false)}
        />
      )}
    </div>
  )
}
