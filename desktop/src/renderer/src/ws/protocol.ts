export type Source = 'mic' | 'system'
export type Mode = 'dual' | 'mic' | 'system'
export type Role = 'me' | 'them'
/** candidate: kullanıcı adaydır. interviewer: kullanıcı mülakatçıdır, okuyacağı cümleyi alır. */
export type SessionRole = 'candidate' | 'interviewer'
export type ProfileSummary = { id: number; name: string }
/** Ortak mülakatta sistem sesindeki cümleyi kim söyledi, kime soruldu. */
export type Speaker = 'interviewer' | 'partner'
export type Addressee = 'me' | 'partner' | 'both' | 'unclear'

export const MODE_SOURCES: Record<Mode, readonly Source[]> = {
  dual: ['mic', 'system'],
  mic: ['mic'],
  system: ['system'],
}

/** İkili ses çerçevesinin ilk baytı. Backend ile aynı olmalı. */
export const SOURCE_PREFIX: Record<Source, number> = { mic: 0, system: 1 }

export type ServerMessage =
  | {
      type: 'started'
      mode: Mode
      role?: SessionRole
      profile: ProfileSummary | null
      partner_name?: string | null
      interviewer?: ProfileSummary | null
    }
  | { type: 'stopped' }
  | { type: 'profile_changed'; profile: ProfileSummary }
  | { type: 'source_status'; source: Source; status: 'listening' | 'lost'; reason?: string }
  | { type: 'transcript'; id: number; source: Source; role: Role; text: string; is_final: boolean }
  | { type: 'translation'; id: number; text: string }
  | { type: 'tag'; id: number; speaker: Speaker; addressee?: Addressee }
  | { type: 'answer_start'; id: number }
  | { type: 'answer_delta'; id: number; text: string }
  /** is_final: mülakatçı rolünde mülakatı kapatan son cümle. */
  | { type: 'answer_done'; id: number; is_final?: boolean }
  | { type: 'answer_translation'; id: number; text: string }
  | { type: 'answer_error'; id: number; message: string }
  | { type: 'error'; message: string }

const SERVER_MESSAGE_TYPE_MAP: Record<ServerMessage['type'], true> = {
  started: true,
  stopped: true,
  profile_changed: true,
  source_status: true,
  transcript: true,
  translation: true,
  tag: true,
  answer_start: true,
  answer_delta: true,
  answer_done: true,
  answer_translation: true,
  answer_error: true,
  error: true,
}

/** Arayüzün tanıdığı sunucu mesajı tipleri; bilinmeyenler yok sayılır. */
export const SERVER_MESSAGE_TYPES: ReadonlySet<string> = new Set(Object.keys(SERVER_MESSAGE_TYPE_MAP))

export type ClientMessage =
  | {
      type: 'start'
      role: SessionRole
      profile_id: number | null
      interviewer_id: number | null
      mode: Mode
      auto_answer: boolean
      natural_speech: boolean
      partner_profile_id: number | null
    }
  | { type: 'set_auto_answer'; enabled: boolean }
  | { type: 'set_natural_speech'; enabled: boolean }
  | { type: 'stop' }
  | { type: 'generate_answer' }
  | { type: 'set_profile'; profile_id: number }
  | { type: 'source_lost'; source: Source }
