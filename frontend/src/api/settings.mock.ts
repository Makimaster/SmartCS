export interface SystemSettings {
  temperature: number
  top_p: number
  max_tokens: number
  escalate_threshold: number
  recommend_count: number
}

export const defaultSettings: SystemSettings = {
  temperature: 0.7,
  top_p: 0.9,
  max_tokens: 2048,
  escalate_threshold: 2,
  recommend_count: 10,
}

let currentSettings = { ...defaultSettings }

export function mockGetSettings(): SystemSettings {
  return currentSettings
}

export function mockUpdateSettings(settings: Partial<SystemSettings>): SystemSettings {
  currentSettings = { ...currentSettings, ...settings }
  return currentSettings
}
