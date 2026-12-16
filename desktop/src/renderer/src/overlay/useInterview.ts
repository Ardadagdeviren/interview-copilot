import { useCallback, useEffect, useReducer, useRef } from 'react'
import { BACKEND_WS_URL } from '../../../shared/constants'
import { type Capture, startCapture, SystemAudioPermissionError } from '../audio/capture'
import { frameAudio } from '../audio/pcm'
import { createStartGuard } from '../audio/startGuard'
import { parseTypedMessage } from '../ws/parseMessage'
import {
  type ClientMessage,
  MODE_SOURCES,
  type Mode,
  SERVER_MESSAGE_TYPES,
  type ServerMessage,
  type Source,
} from '../ws/protocol'
import { initialSessionState, sessionReducer, type SessionState } from './sessionReducer'

const RECONNECT_DELAY_MS = 1_500
const SOURCE_LABELS: Record<Source, string> = { mic: 'Mikrofon', system: 'Sistem sesi' }
const SCREEN_PERMISSION_HINT =
  'Sistem sesi için macOS "Ekran ve Sistem Sesi Kaydı" izni gerekli. İzni verip uygulamayı yeniden başlat.'

export type AnswerOptions = {
  autoAnswer: boolean
  naturalSpeech: boolean
  /** Ortak mülakatta aynı anda görüşülen diğer adayın profili. */
  partnerProfileId: number | null
}

/** Adaysan kendi profilin; mülakatçıysan mülakatçı profili ve (varsa) adayın CV'si. */
export type StartTarget =
  | { role: 'candidate'; profileId: number }
  | { role: 'interviewer'; interviewerId: number; candidateProfileId: number | null }

export type Interview = {
  state: SessionState
  start: (target: StartTarget, mode: Mode, micId: string, options: AnswerOptions) => Promise<void>
  stop: () => void
  generateAnswer: () => void
  setProfile: (profileId: number) => void
  /** Otomatik cevap: soru bitince cevap kendiliğinden üretilir. */
  setAutoAnswer: (enabled: boolean) => void
  /** Doğal konuşma: cevaba dolgu sözcükleri ve küçük duraklamalar eklenir. */
  setNaturalSpeech: (enabled: boolean) => void
  dismissNotice: () => void
}

function parseServerMessage(raw: unknown): ServerMessage | null {
  return parseTypedMessage<ServerMessage>(raw, SERVER_MESSAGE_TYPES)
}

export function useInterview(): Interview {
  const [state, dispatch] = useReducer(sessionReducer, initialSessionState)
  const socketRef = useRef<WebSocket | null>(null)
  const capturesRef = useRef<readonly Capture[]>([])
  const isLiveRef = useRef(false)
  const startGuardRef = useRef(createStartGuard())

  const stopCaptures = useCallback(() => {
    for (const capture of capturesRef.current) capture.stop()
    capturesRef.current = []
  }, [])

  const send = useCallback((message: ClientMessage) => {
    const socket = socketRef.current
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message))
  }, [])

  useEffect(() => {
    let isDisposed = false
    let retryTimer: ReturnType<typeof setTimeout> | undefined

    const connect = (): void => {
      const socket = new WebSocket(BACKEND_WS_URL)
      socket.binaryType = 'arraybuffer'
      socketRef.current = socket
      socket.onopen = () => dispatch({ type: 'connection', isOpen: true })
      socket.onmessage = (event) => {
        const message = parseServerMessage(event.data)
        if (!message) return
        if (message.type === 'started') isLiveRef.current = true
        if (message.type === 'stopped') isLiveRef.current = false
        // Başlatma başarısız olduysa açık kalan mikrofonu/sistem sesini bırak.
        const isFailedStart = message.type === 'error' && !isLiveRef.current
        if (message.type === 'stopped' || isFailedStart) stopCaptures()
        dispatch({ type: 'server', message })
      }
      socket.onclose = () => {
        if (isDisposed) return
        isLiveRef.current = false
        startGuardRef.current.invalidate()
        stopCaptures()
        dispatch({ type: 'connection', isOpen: false })
        retryTimer = setTimeout(connect, RECONNECT_DELAY_MS)
      }
    }
    connect()

    return () => {
      isDisposed = true
      clearTimeout(retryTimer)
      startGuardRef.current.invalidate()
      stopCaptures()
      socketRef.current?.close()
    }
  }, [stopCaptures])

  const start = useCallback(
    async (target: StartTarget, mode: Mode, micId: string, options: AnswerOptions) => {
      dispatch({ type: 'starting' })
      stopCaptures()
      const token = startGuardRef.current.begin()
      const results = await Promise.allSettled(
        MODE_SOURCES[mode].map((source) =>
          startCapture(source, micId, {
            onChunk: (pcm) => {
              const socket = socketRef.current
              if (socket?.readyState === WebSocket.OPEN) socket.send(frameAudio(source, pcm))
            },
            onEnded: () => send({ type: 'source_lost', source }),
          }),
        ),
      )
      const opened = results.flatMap((result) => (result.status === 'fulfilled' ? [result.value] : []))
      if (!startGuardRef.current.isCurrent(token)) {
        // Açılış sürerken durduruldu, soket koptu ya da yeni başlatma geldi.
        for (const capture of opened) capture.stop()
        return
      }
      const failed = MODE_SOURCES[mode].filter((_, index) => results[index].status === 'rejected')
      capturesRef.current = opened
      const needsScreenPermission = results.some(
        (result) => result.status === 'rejected' && result.reason instanceof SystemAudioPermissionError,
      )
      const action = needsScreenPermission ? 'screen-settings' : undefined
      for (const result of results) {
        if (result.status === 'rejected') console.error('Ses kaynağı açılamadı:', result.reason)
      }
      if (capturesRef.current.length === 0) {
        const message = needsScreenPermission
          ? SCREEN_PERMISSION_HINT
          : 'Ses kaynağı açılamadı. Mikrofon iznini ve ses aygıtını kontrol et.'
        dispatch({ type: 'server', message: { type: 'error', message } })
        dispatch({ type: 'notice', message, action })
        return
      }
      const isInterviewer = target.role === 'interviewer'
      send({
        type: 'start',
        role: target.role,
        profile_id: isInterviewer ? target.candidateProfileId : target.profileId,
        interviewer_id: isInterviewer ? target.interviewerId : null,
        mode,
        auto_answer: options.autoAnswer,
        natural_speech: options.naturalSpeech,
        partner_profile_id: isInterviewer ? null : options.partnerProfileId,
      })
      for (const source of failed) send({ type: 'source_lost', source })
      if (failed.length > 0) {
        const names = failed.map((source) => SOURCE_LABELS[source]).join(', ')
        const hint = needsScreenPermission ? ` ${SCREEN_PERMISSION_HINT}` : ''
        dispatch({
          type: 'notice',
          message: `${names} açılamadı; kalan kaynakla devam ediliyor.${hint}`,
          action,
        })
      }
    },
    [send, stopCaptures],
  )

  const stop = useCallback(() => {
    startGuardRef.current.invalidate()
    stopCaptures()
    send({ type: 'stop' })
  }, [send, stopCaptures])

  const generateAnswer = useCallback(() => send({ type: 'generate_answer' }), [send])
  const setProfile = useCallback(
    (profileId: number) => send({ type: 'set_profile', profile_id: profileId }),
    [send],
  )
  const setAutoAnswer = useCallback(
    (enabled: boolean) => send({ type: 'set_auto_answer', enabled }),
    [send],
  )
  const setNaturalSpeech = useCallback(
    (enabled: boolean) => send({ type: 'set_natural_speech', enabled }),
    [send],
  )
  const dismissNotice = useCallback(() => dispatch({ type: 'notice', message: null }), [])

  return { state, start, stop, generateAnswer, setProfile, setAutoAnswer, setNaturalSpeech, dismissNotice }
}
