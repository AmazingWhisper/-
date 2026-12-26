export function availableActions(ticket, user) {
  if (!ticket || !user || !['admin', 'handler'].includes(user.role)) return []
  const admin = user.role === 'admin'
  const own = ticket.assignee_id != null && String(ticket.assignee_id) === String(user.id)
  const status = ticket.status
  if (['closed', 'rejected'].includes(status)) return admin ? ['reopen'] : []
  if (status === 'resolved') return admin ? ['close', 'reopen'] : []
  const actions = []
  if (admin) actions.push('assign')
  if (['pending', 'assigned'].includes(status) && (own || (admin && ticket.assignee_id != null))) actions.push('start')
  if (status === 'processing' && (admin || own)) actions.push('resolve')
  if (admin && ['pending', 'assigned', 'processing'].includes(status)) actions.push('reject')
  return actions
}

export function routeDestination(role, redirect) {
  const fallback = role === 'user' ? '/submit' : '/dashboard'
  if (typeof redirect !== 'string' || !/^\/(dashboard|submit|tickets(?:\/\d+)?|reports|settings|users)(?:\?.*)?$/.test(redirect)) return fallback
  if (role !== 'admin' && /^\/(settings|users)(?:\?|$)/.test(redirect)) return fallback
  if (role === 'user' && /^\/(dashboard|reports)(?:\?|$)/.test(redirect)) return fallback
  return redirect
}

export function downloadName(disposition = '') {
  const encoded = disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1]
  if (encoded) {
    try { return decodeURIComponent(encoded).replaceAll(/[\\/]/g, '_') } catch { /* use plain fallback */ }
  }
  return (disposition.match(/filename="?([^";]+)"?/i)?.[1] || '工单列表.csv').replaceAll(/[\\/]/g, '_')
}