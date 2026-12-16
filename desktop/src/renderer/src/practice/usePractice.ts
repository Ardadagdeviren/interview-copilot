import { useCallback, useEffect, useReducer, useRef } from 'react'
import { BACKEND_PRACTICE_WS_URL } from '../../../shared/constants'
import { type Capture, startCapture } from '../audio/capture'
import { frameAudio } from '../audio/pcm'
import { createStartGuard } from '../audio/startGuard'
import { initialPracticeState, type PracticeState, practiceReducer } from './practiceReducer'
import { parseTypedMessage } from '../ws/parseMessage'
import { PRACTICE_SERVER_MESSAGE_TYPES, type PracticeClientMessage, type PracticeServerMessage } from './protocol'

const RECONNECT_DELAY_MS = 1_500
const MIC_ERROR = 'Mikrofon açılamadı. Mikrofon iznini ve ses aygıtını kontrol et.'

export type Practice = {
  state: PracticeState
  start: (interviewerId: number, candidateProfileId: number | null, micId: string) => Promise<void>
  stop: () => void
  /** Aday cevabını bitirdi; susma süresini beklemeden sıra mülakatçıya geçer. */
  doneSpeaking: () => void
  /** Son mülakatın geri bildirim raporunu ister. */
  requestFeedback: () => void
  dismissError: () => void
}

function parseMessage(raw: unknown): PracticeServerMessage | null {
  return parseTypedMessage<PracticeServerMessage>(raw, PRACTICE_SERVER_MESSAGE_TYPES)
}

const isTerminal = (message: PracticeServerMessage): boolean =>
  message.type === 'practice_stopped' || message.type === 'practice_ended'

export function usePractice(): Practice {
  const [state, dispatch] = useReducer(practiceReducer, initialPracticeState)
  const socketRef = useRef<WebSocket | null>(null)
  const captureRef = useRef<Capture | null>(null)
  const isLiveRef = useRef(false)
  const startGuardRef = useRef(createStartGuard())

  const stopCapture = useCallback(() => {
    captureRef.current?.stop()
    captureRef.current = null
  }, [])

  const send = useCallback((message: PracticeClientMessage) => {
    const socket = socketRef.current
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message))
  }, [])

  useEffect(() => {
    let isDisposed = false
    let retryTimer: ReturnType<typeof setTimeout> | undefined

    const connect = (): void => {
      const socket = new WebSocket(BACKEND_PRACTICE_WS_URL)
      socket.binaryType = 'arraybuffer'
      socketRef.current = socket
      socket.onopen = () => dispatch({ type: 'connection', isOpen: true })
      socket.onmessage = (event) => {
        const message = parseMessage(event.data)
        if (!message) return
        if (message.type === 'practice_started') isLiveRef.current = true
        // Başlatma başarısızsa veya mülakat bittiyse mikrofon bırakılır.
        const isFailedStart = message.type === 'error' && !isLiveRef.current
        if (isTerminal(message) || isFailedStart) {
          isLiveRef.current = false
          stopCapture()
        }
        dispatch({ type: 'server', message })
        // Mülakat doğal olarak bitince rapor kendiliğinden istenir.
        if (message.type === 'practice_ended') {
          dispatch({ type: 'feedback_requested' })
          socket.send(JSON.stringify({ type: 'request_feedback' } satisfies PracticeClientMessage))
        }
      }
      socket.onclose = () => {
        if (isDisposed) return
        isLiveRef.current = false
        startGuardRef.current.invalidate()
        stopCapture()
        dispatch({ type: 'connection', isOpen: false })
        retryTimer = setTimeout(connect, RECONNECT_DELAY_MS)
      }
    }
    connect()

    return () => {
      isDisposed = true
      clearTimeout(retryTimer)
      startGuardRef.current.invalidate()
      stopCapture()
      socketRef.current?.close()
    }
  }, [stopCapture])

  const start = useCallback(
    async (interviewerId: number, candidateProfileId: number | null, micId: string) => {
      dispatch({ type: 'starting' })
      stopCapture()
      const token = startGuardRef.current.begin()
      let capture: Capture
      try {
        capture = await startCapture('mic', micId, {
          onChunk: (pcm) => {
            const socket = socketRef.current
            if (socket?.readyState === WebSocket.OPEN) socket.send(frameAudio('mic', pcm))
          },
          onEnded: () => send({ type: 'source_lost' }),
        })
      } catch (error) {
        console.error('Mikrofon açılamadı:', error)
        if (startGuardRef.current.isCurrent(token)) {
          dispatch({ type: 'server', message: { type: 'error', message: MIC_ERROR } })
        }
        return
      }
      if (!startGuardRef.current.isCurrent(token)) {
        // Açılış sürerken durduruldu, soket koptu ya da yeni başlatma geldi.
        capture.stop()
        return
      }
      captureRef.current = capture
      send({ type: 'practice_start', interviewer_id: interviewerId, candidate_profile_id: candidateProfileId })
    },
    [send, stopCapture],
  )

  const stop = useCallback(() => {
    startGuardRef.current.invalidate()
    stopCapture()
    send({ type: 'practice_stop' })
  }, [send, stopCapture])

  const doneSpeaking = useCallback(() => send({ type: 'done_speaking' }), [send])
  const requestFeedback = useCallback(() => {
    dispatch({ type: 'feedback_requested' })
    send({ type: 'request_feedback' })
  }, [send])
  const dismissError = useCallback(() => dispatch({ type: 'error', message: null }), [])

  return { state, start, stop, doneSpeaking, requestFeedback, dismissError }
}
