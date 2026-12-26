import http from './http'
export const getReports = () => http.get('/reports')
export const generateReport = data => http.post('/reports/generate', data)