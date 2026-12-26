import http from './http'
import { downloadName } from '../utils/contracts'
export const getTickets = params => http.get('/tickets', { params })
export const getTicket = id => http.get(`/tickets/${id}`)
export const createTicket = data => http.post('/tickets', data)
export const updateTicket = (id, data) => http.put(`/tickets/${id}`, data)
export const deleteTicket = id => http.delete(`/tickets/${id}`)
export const analyzeTicket = id => http.post(`/tickets/${id}/analyze`)
export const previewAnalyze = data => http.post('/tickets/preview-analyze', data)
export const batchAnalyze = ticket_ids => http.post('/tickets/batch-analyze', { ticket_ids })
export const transitionTicket = (id, data) => http.post(`/tickets/${id}/transition`, data)
export async function exportTickets(params) {
  const response = await http.get('/tickets/export', { params, responseType: 'blob' })
  const url = URL.createObjectURL(response.data)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = downloadName(response.headers['content-disposition'])
  document.body.append(anchor)
  anchor.click()
  anchor.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}