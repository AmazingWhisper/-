import http from './http'
export const getLlmSettings = () => http.get('/settings/llm')
export const saveLlmSettings = data => http.put('/settings/llm', data)
export const testLlmSettings = () => http.post('/settings/llm/test')