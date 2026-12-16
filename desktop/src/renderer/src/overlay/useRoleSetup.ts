import { useState } from 'react'
import type { Interviewer } from '../api/interviewers'
import type { Profile } from '../api/profiles'
import type { SessionRole } from '../ws/protocol'
import { readStoredId, storeId } from './storedChoice'
import { useInterviewers } from './useBackendList'

const ROLE_STORAGE_KEY = 'copilot.role'
const INTERVIEWER_STORAGE_KEY = 'copilot.interviewerId'
const CANDIDATE_CV_STORAGE_KEY = 'copilot.candidateCvId'

function readStoredRole(): SessionRole {
  return localStorage.getItem(ROLE_STORAGE_KEY) === 'interviewer' ? 'interviewer' : 'candidate'
}

export type RoleSetup = {
  role: SessionRole
  chooseRole: (role: SessionRole) => void
  interviewers: readonly Interviewer[]
  /** Mülakatçı rolünde kullanıcının yerine konuşacağı mülakatçı. */
  interviewer: Interviewer | null
  chooseInterviewer: (id: number) => void
  /** Mülakatçının önceden okuduğu adayın CV'si; yoksa null. */
  candidateCvId: number | null
  chooseCandidateCv: (id: number | null) => void
  error: string | null
}

/** Mülakatçı rolüyle ilgili seçimler; uygulama yeniden açılınca hatırlanır. */
export function useRoleSetup(isBackendReady: boolean, profiles: readonly Profile[]): RoleSetup {
  const { items: interviewers, error } = useInterviewers(isBackendReady)
  const [role, setRole] = useState<SessionRole>(readStoredRole)
  const [storedInterviewerId, setStoredInterviewerId] = useState(() => readStoredId(INTERVIEWER_STORAGE_KEY))
  const [storedCvId, setStoredCvId] = useState(() => readStoredId(CANDIDATE_CV_STORAGE_KEY))

  const interviewer = interviewers.find((item) => item.id === storedInterviewerId) ?? interviewers[0] ?? null
  const candidateCvId = profiles.some((profile) => profile.id === storedCvId) ? storedCvId : null

  const chooseRole = (next: SessionRole): void => {
    setRole(next)
    localStorage.setItem(ROLE_STORAGE_KEY, next)
  }
  const chooseInterviewer = (id: number): void => {
    setStoredInterviewerId(id)
    storeId(INTERVIEWER_STORAGE_KEY, id)
  }
  const chooseCandidateCv = (id: number | null): void => {
    setStoredCvId(id)
    storeId(CANDIDATE_CV_STORAGE_KEY, id)
  }

  return {
    role,
    chooseRole,
    interviewers,
    interviewer,
    chooseInterviewer,
    candidateCvId,
    chooseCandidateCv,
    error,
  }
}
