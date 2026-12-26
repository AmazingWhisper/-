import http from './http'
export const getOverview = days => http.get('/analytics/overview', { params: { days } })