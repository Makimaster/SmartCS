import request from './request'

export interface SystemSettings {
  temperature: number
  top_p: number
  max_tokens: number
  escalate_threshold: number
  recommend_count: number
}

export const settingsApi = {
  get: () => request.get('/settings') as Promise<SystemSettings>,
  update: (payload: SystemSettings) => request.put('/settings', payload) as Promise<SystemSettings>,
}
