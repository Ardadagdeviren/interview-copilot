import { request } from './http'

export type ProfileInput = {
  name: string
  cv: string
  job_posting: string
  company_info: string
  projects: string
}

export type Profile = ProfileInput & { id: number; created_at: string; updated_at: string }

export const EMPTY_PROFILE: ProfileInput = {
  name: '',
  cv: '',
  job_posting: '',
  company_info: '',
  projects: '',
}

const BASE_PATH = '/api/profiles'

export const profilesApi = {
  list: () => request<Profile[]>(BASE_PATH),
  create: (data: ProfileInput) =>
    request<Profile>(BASE_PATH, { method: 'POST', body: JSON.stringify(data) }),
  update: (id: number, data: ProfileInput) =>
    request<Profile>(`${BASE_PATH}/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  remove: (id: number) => request<null>(`${BASE_PATH}/${id}`, { method: 'DELETE' }),
  duplicate: (id: number) => request<Profile>(`${BASE_PATH}/${id}/duplicate`, { method: 'POST' }),
}
